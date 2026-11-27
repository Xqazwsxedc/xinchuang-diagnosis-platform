"""Export the small, labeled SMD window used by the AT demonstration."""

import csv
import gzip
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "Model" / "dataset" / "SMD"
DESTINATION = ROOT / "apps" / "model-server" / "demo" / "at_smd_1000.csv.gz"
START = 15649
COUNT = 1000


def main() -> None:
    values = np.load(SOURCE / "SMD_test.npy", mmap_mode="r")
    labels = np.load(SOURCE / "SMD_test_label.npy", mmap_mode="r")
    if values.shape[1] != 38 or len(values) < START + COUNT or len(labels) < START + COUNT:
        raise ValueError("SMD source does not contain the expected 38-dimensional window")
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(DESTINATION, "wt", newline="", encoding="utf-8", compresslevel=9) as stream:
        writer = csv.writer(stream)
        writer.writerow(["sample_index", "source_index", "original_label", *(f"f{i:02d}" for i in range(1, 39))])
        for sample_index in range(COUNT):
            source_index = START + sample_index
            writer.writerow([sample_index, source_index, int(labels[source_index]),
                             *(format(float(value), ".9g") for value in values[source_index])])
    print(f"Exported {COUNT} SMD rows to {DESTINATION}")


if __name__ == "__main__":
    main()
