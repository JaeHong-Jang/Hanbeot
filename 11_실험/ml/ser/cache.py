"""표본 음성 캐시: 흩어진 134 wav 구간을 파일·시각 순으로 한 번 읽어 int16 한 파일로 모은다.

이유: 무작위 구간 읽기는 디스크 대기로 GPU가 놀았다(초당 14구간, IO 압력 74%, 2026-11-29).
캐시는 train200 약 23GB라 페이지 캐시(61GB)에 거의 올라가 학습 중 무작위 접근이 빠르다.

출력: 11_실험/runs/audio_cache/<sample>.int16.npy (전체 샘플 이어붙임) + <sample>.index.npy (N, 2) [시작, 길이]
      행 순서는 표본 manifest 순서 그대로다. git 제외, PC 밖 반출 금지.
사용: python -m ser.cache --samples dev calib_a train200 test
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ser.audio import SAMPLE_RATE, read_segment

CACHE = Path(__file__).resolve().parents[2] / "runs" / "audio_cache"
MAX_SEC = 10.0


def lengths_of(rows: list[dict[str, Any]]) -> NDArray[np.int64]:
    starts = np.array([int(r["start"] * SAMPLE_RATE) for r in rows])
    stops = np.array([min(int(r["end"] * SAMPLE_RATE), int(r["start"] * SAMPLE_RATE) + int(MAX_SEC * SAMPLE_RATE))
                      for r in rows])
    return stops - starts


def build(sample: str, rows: list[dict[str, Any]], threads: int) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    lengths = lengths_of(rows)
    offsets = np.concatenate([[0], np.cumsum(lengths)[:-1]])
    store = np.lib.format.open_memmap(CACHE / f"{sample}.int16.npy.part", mode="w+", dtype=np.int16,
                                      shape=(int(lengths.sum()),))
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["audio_path"], rows[i]["start"]))
    started = time.time()

    def load(index: int) -> int:
        wave = read_segment(rows[index], max_sec=MAX_SEC)
        size = min(len(wave), int(lengths[index]))
        store[offsets[index]:offsets[index] + size] = np.clip(wave[:size] * 32768, -32768, 32767).astype(np.int16)
        return index

    with ThreadPoolExecutor(threads) as pool:
        for done, _ in enumerate(pool.map(load, order, chunksize=64), start=1):
            if done % 20000 == 0:
                print(f"[cache/{sample}] {done}/{len(rows)} {done / (time.time() - started):.0f}/s", flush=True)
    store.flush()
    (CACHE / f"{sample}.int16.npy.part").rename(CACHE / f"{sample}.int16.npy")
    np.save(CACHE / f"{sample}.index.npy", np.stack([offsets, lengths], axis=1))
    print(f"[cache/{sample}] done {len(rows)} in {time.time() - started:.0f}s", flush=True)


class CachedAudio:
    """캐시에서 행 번호로 float32 파형을 꺼낸다."""

    def __init__(self, sample: str, in_memory: bool = False) -> None:
        """in_memory=True면 통째로 RAM에 올린다. WSL이 페이지 캐시를 비우고 디스크가 느려서(5~15MB/s)
        학습 표본은 프로세스 메모리에 두고 DataLoader 워커가 fork로 함께 쓴다."""
        mapped = np.load(CACHE / f"{sample}.int16.npy", mmap_mode="r")
        self.data = np.array(mapped) if in_memory else mapped
        self.index = np.load(CACHE / f"{sample}.index.npy")

    def __getitem__(self, row: int) -> NDArray[np.float32]:
        offset, length = self.index[row]
        return self.data[offset:offset + length].astype(np.float32) / 32768.0


def exists(sample: str) -> bool:
    return (CACHE / f"{sample}.index.npy").exists()


def main() -> None:
    from ser.embed import read_rows

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", nargs="+", default=["dev", "calib_a", "train200", "test"])
    parser.add_argument("--threads", type=int, default=6)
    args = parser.parse_args()
    for sample in args.samples:
        if not exists(sample):
            build(sample, read_rows(sample), args.threads)


if __name__ == "__main__":
    main()
