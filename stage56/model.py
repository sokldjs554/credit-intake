"""Train a PyTorch split head on measurable cues from two rendered pages and their text."""

from dataclasses import dataclass
import re
import numpy as np
import torch
from torch import nn
from stage52.continuity import norm


@dataclass
class Page:
    ink: np.ndarray
    summary: np.ndarray
    header: str
    tail: str
    grams: frozenset
    counter: tuple
    start: np.ndarray
    end: np.ndarray


def describe(im, text):
    # Visible pixels only. No PDF resource names, IDs, bookmarks or absolute page indices.
    gray = np.asarray(im.convert("L").resize((128, 176)), dtype=np.float32)
    x = (255 - gray) / 255
    ys, xs = np.where(x > 0.15)
    margins = (
        [0, 0, 0, 0]
        if not len(ys)
        else [ys.min() / 176, 1 - ys.max() / 176, xs.min() / 128, 1 - xs.max() / 128]
    )
    lines = x.mean(1)
    ink = x.mean(0)
    layout = np.r_[
        margins,
        x.mean(),
        x.std(),
        (x > 0.3).mean(),
        lines.std(),
        ink.std(),
        [(lines[t:u] > 0.05).mean() for t, u in [(0, 25), (25, 145), (145, 176)]],
        [x[t:u].mean() for t, u in [(0, 15), (15, 36), (36, 110), (110, 160), (160, 176)]],
        [(lines > t).mean() for t in (0.02, 0.07, 0.16, 0.3)],
    ]
    s = norm(text)
    head = s[:120]
    tail = s[-130:]

    def bits(fragment, patterns):
        return [float(bool(re.search(p, fragment))) for p in patterns]

    counter = ()
    for a, b in re.findall(r"(?<![0-9./])(\d{1,2})/(\d{1,2})(?![0-9./])", tail + " " + head[:26]):
        if 1 <= int(a) <= int(b) <= 20 and int(b) > 1:
            counter = (int(a), int(b))
    for a, b in re.findall(r"\((\d{1,2})-(\d{1,2})\)", tail):
        if 1 <= int(b) <= int(a) <= 20 and int(a) > 1:
            counter = (int(b), int(a))
    start = bits(
        head[:55],
        [
            r"신청서|신고서|청구서|요청서|의뢰서|거래신청",
            r"약정서|계약서",
            r"확인서|위임장|동의서",
            r"약관|특약",
            r"고객.{0,3}용|보관용|발급용|교부용",
            r"영업점용|은행용|은행사용",
            r"제1조|제1장",
            r"^제(?:[2-9]|\d\d)조",
            r"^(?:\(?[2-9][).]|[가-하][.]|[①-⑳]|니다|경우|하여|있다|습니다|또는)",
            r"별지|안내|첨부|유의|작성|요령|예시|접수증",
            r"개인.{0,5}정보|증빙|복사란",
            r"준법|시행|개정|심의|승인",
            r"대표자|성명|고객명|주민|신청인|계좌번호|거래처",
        ],
    )
    start += bits(head, [r"제1조", r"은행앞|귀중|지점앞|신청일"]) + [
        int(bool(counter and counter[0] == 1)),
        int(bool(counter and counter[0] > 1)),
        int(bool(text.strip())),
    ]
    end = bits(
        tail,
        [
            r"서명|날인|인감|신청인|대표자|\(인\)",
            r"시행|부칙|준법|개정",
            r"귀중|지점앞|은행앞",
            r"다[.]$|끝[.]?$|습니다[.]?$",
        ],
    ) + [
        int(bool(counter and counter[0] == counter[1])),
        int(bool(counter and counter[0] < counter[1])),
    ]
    clean = re.sub("[^가-힣A-Z0-9]", "", s)[:2500]
    return Page(
        x,
        layout,
        head,
        tail,
        frozenset(clean[i : i + 3] for i in range(len(clean) - 2)),
        counter,
        np.asarray(start),
        np.asarray(end),
    )


def features(a, b):
    left, right = a.ink, b.ink
    sims = []
    for x, y in [
        (left, right),
        (left[:26], right[:26]),
        (left[-21:], right[-21:]),
        (left.mean(0), right.mean(0)),
        (left.mean(1), right.mean(1)),
    ]:
        sims.extend(
            [
                np.sum(x * y) / max(1e-7, float(np.linalg.norm(x) * np.linalg.norm(y))),
                np.abs(x - y).mean(),
            ]
        )

    def overlap(x, y):
        return len(x & y) / max(1, len(x | y))

    def bands(t):
        return set(t[i : i + 3] for i in range(len(t) - 2))

    txt = [
        overlap(a.grams, b.grams),
        overlap(bands(a.header), bands(b.header)),
        overlap(bands(a.tail), bands(b.tail)),
        float(bool(a.header and a.header[:8] == b.header[:8])),
        float(bool(a.tail and a.tail[-12:] == b.tail[-12:])),
        float(bool(a.counter and b.counter and b.counter == (a.counter[0] + 1, a.counter[1]))),
    ]
    return np.r_[
        sims, np.abs(a.summary - b.summary), a.summary[-9:], b.summary, txt, a.end, b.start
    ].astype("float32")


def network(dim):
    return nn.Sequential(
        nn.Linear(dim, 32), nn.SiLU(), nn.Dropout(0.15), nn.Linear(32, 1), nn.Flatten(0)
    )


def fit(x, y, weights, seed):
    torch.manual_seed(seed)
    data = torch.from_numpy(x)
    target = torch.tensor(y, dtype=torch.float32)
    w = torch.tensor(weights, dtype=torch.float32)
    mu = (data * w[:, None]).sum(0)
    scale = ((data - mu).square() * w[:, None]).sum(0).sqrt().clamp_min(0.01)
    z = ((data - mu) / scale).clamp(-4, 4)
    net = network(x.shape[1])
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.008, weight_decay=0.04)
    trace = []
    for step in range(1, 81):
        net.train()
        optimizer.zero_grad(set_to_none=True)
        loss = nn.functional.binary_cross_entropy_with_logits(
            net(z), target, weight=w, reduction="sum"
        )
        if not torch.isfinite(loss):
            raise ValueError("nonfinite loss")
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(), 2, error_if_nonfinite=True)
        optimizer.step()
        if step in (1, 20, 40, 60, 80):
            trace.append([step, round(loss.item(), 7)])
    return (mu, scale, net.eval()), trace


@torch.inference_mode()
def probabilities(bundle, pages):
    if not pages:
        raise ValueError("empty packet")
    if len(pages) == 1:
        return []
    z = torch.from_numpy(np.stack([features(a, b) for a, b in zip(pages, pages[1:])]))
    return forward(bundle, z)


@torch.inference_mode()
def forward(bundle, z):
    p = torch.stack(
        [net(((z - mu) / scale).clamp(-4, 4)).sigmoid() for mu, scale, net in bundle]
    ).mean(0)
    if not torch.isfinite(p).all():
        raise ValueError("nonfinite score")
    return [round(v, 6) for v in p.tolist()]
