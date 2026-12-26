"""Capture decoded tokens for the same eight public image pairs, in a separate run."""
import sys
from pathlib import Path
from unittest.mock import patch



class Capture:
    def __init__(self, processor):
        self.processor = processor

    def __call__(self, *args, **kwargs):
        return self.processor(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self.processor, name)

    def decode(self, tokens, **kwargs):
        self.ids = tokens.tolist()
        self.raw = self.processor.decode(tokens, **kwargs)
        return self.raw


def main(model, cache, source, out):
    from . import second
    original = second.infer

    def probe(net, processor, images):
        capture = Capture(processor)
        result = original(net, capture, images)
        return dict(**result, raw=capture.raw, ids=capture.ids)

    with patch.object(second, "infer", probe):
        second.run(model, cache, source, out)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
