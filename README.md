# schemadiff

A zero-dependency Python CLI and library to detect schema changes, column drops, type mismatches, and sudden null-rate spikes between two CSV files.

Built for data pipelines and cron jobs where upstream exports silently change structure without warning.

## Installation

```bash
git clone [https://github.com/YOUR_USERNAME/schemadiff.git](https://github.com/puneetgoswami1/schemadiff.git)
cd schemadiff
pip install -e .