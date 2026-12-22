# 31단계 · 아래 A, B, C의 raise NotImplementedError 세 곳을 직접 교체하세요.
from hashlib import sha256
import unicodedata

FIELDS = ("writer", "transaction", "template")
UNKNOWN = {"", "-", "unknown", "null", "n/a", "none", "미상"}


def normalize(value):
    """A. 그룹 코드 정리 → 문자열 또는 None.

    문자열이 아니면 None. 문자열이면 NFKC 정규화 → 양끝 공백 제거 → casefold.
    정리한 결과가 UNKNOWN에 속하면 None. '001'과 '1'은 구별하세요.
    예) ' Ｗ０３ ' → 'w03', 'Ｎ／Ａ' → None
    """
    if not isinstance(value, str):
        return None
    code = unicodedata.normalize("NFKC", value).strip().casefold()
    return None if code in UNKNOWN else code


def components(rows):
    """B. 직접·간접으로 연결된 페이지를 묶어 list[set[str]]로 반환.

    각 행은 유효하고 고유한 id를 가집니다. 나머지 세 필드는 누락될 수 있습니다.
    같은 필드 안에서만 normalize 결과를 비교하세요. None은 연결에 쓰지 않습니다.
    누락된 행도 알려진 값으로는 연결합니다. 단독 페이지도 포함하세요.
    예) A와 B는 writer가 같고 B와 C는 transaction이 같으면 [{'A','B','C'}].
    힌트: 아래 Links를 쓰면 이미 만난 (필드명, 값)별 첫 id만 기억하면 됩니다.
    links.join(이전_id, 현재_id)로 연결하고 links.groups()를 반환하세요.
    """
    links = Links(row["id"] for row in rows)
    first_seen = {}
    for row in rows:
        for field in FIELDS:
            code = normalize(row.get(field))
            if code is None:
                continue
            key = (field, code)
            if key in first_seen:
                links.join(first_seen[key], row["id"])
            else:
                first_seen[key] = row["id"]
    return links.groups()


def split_pages(rows):
    """C. 페이지별 배정 결과를 dict[id, str]로 반환.

    index_pages(rows)는 중복·잘못된 id를 거부합니다. components(rows)로 묶으세요.
    그룹 내 어느 행이든 세 필드 중 하나가 미상이면 그룹 전체를 'quarantine'에 둡니다.
    나머지는 bucket(min(group))을 그룹당 한 번 호출해 모두 같은 곳에 배정하세요.
    빈 입력은 {}. 원본 행이나 순서를 바꾸지 마세요. 개별 페이지에 비율을 강제하지 않습니다.
    """
    by_id = index_pages(rows)
    assignments = {}
    for group in components(rows):
        uncertain = any(
            normalize(by_id[page_id].get(field)) is None
            for page_id in group
            for field in FIELDS
        )
        split = "quarantine" if uncertain else bucket(min(group))
        for page_id in group:
            assignments[page_id] = split
    return assignments


# 여기부터 제공 코드입니다. 아래는 수정할 필요가 없습니다.
class Links:
    """서로소 집합. id 두 개를 연결하고 현재 그룹들을 반환합니다."""
    def __init__(self, ids):
        self.parent = {i: i for i in ids}
        self.size = dict.fromkeys(self.parent, 1)

    def root(self, i):
        while i != self.parent[i]:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a, b):
        a, b = self.root(a), self.root(b)
        if a != b:
            if self.size[a] < self.size[b]:
                a, b = b, a
            self.parent[b] = a
            self.size[a] += self.size[b]

    def groups(self):
        out = {}
        for i in self.parent:
            out.setdefault(self.root(i), set()).add(i)
        return list(out.values())


def index_pages(rows):
    index = {}
    for row in rows:
        i = row.get("id")
        if not isinstance(i, str) or not i or i.strip() != i or i in index:
            raise ValueError("비어 있거나 중복된 페이지 ID를 확인하세요.")
        index[i] = row
    return index


def bucket(anchor):
    """고정 자료에서 그룹별 기대 비율은 train 70, dev 10, cal 5, lock 15%."""
    digest = sha256(("credit31/v1/" + anchor).encode("utf-8")).digest()
    n = int.from_bytes(digest[:8], "big") % 100
    return "train" if n < 70 else "dev" if n < 80 else "cal" if n < 85 else "lock"
