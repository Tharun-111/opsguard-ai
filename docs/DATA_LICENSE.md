# Data provenance and license

The benchmark uses the Blue Gene/L (BGL) dataset curated by LogHub, a publicly
documented supercomputer log benchmark. These records are not a replay of
current production telemetry.

- Source repository: https://github.com/logpai/loghub/tree/master/BGL
- LogHub paper: *Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics*,
  https://arxiv.org/abs/2008.06448
- Versioned full archive: https://zenodo.org/records/8196385 (DOI 10.5281/zenodo.8196385).
- Research/academic usage condition and required notice:
  https://zenodo.org/records/8196385, description/license notice.
- Full archive URL: https://zenodo.org/records/8196385/files/BGL.zip?download=1
  (published MD5 `4452953c470f2d95fcb32d5f6e733f7a`; 57.5 MB as listed).
- Official sample pinned to the byte-identical upstream commit:
  `dd61d0952749ee7963bde24220d1be5ede023033`, under BGL/BGL_2k.log.
  SHA-256 `2a819ea540909db682005c9cf948387a40729b5c2e9f19d430e29ce704825496`.
  Actual sample size: 317,150 bytes; 2,000 lines including the final line without
  newline.

## LogHub's required license notice

The datasets are freely available for research or academic work, subject to the following condition:
For any usage or distribution of the loghub datasets, please refer to the loghub repository URL
(https://github.com/logpai/loghub) and cite the loghub paper (Loghub: A Large Collection of System Log
Datasets for AI-driven Log Analytics) where applicable. The above license notice shall be included
in all copies of the datasets.

Zenodo separately lists CC BY 4.0 in its rights metadata; OpsGuard follows the
research/academic usage wording rather than claiming broader production rights.
This is a portfolio research benchmark, not a production-data product. Source
archives and log files remain in ignored `data/private/`. The downloader writes
a license notice alongside them. Do not upload the raw or normalized log text,
identifiers, source archive or model weights to a public repository.
The aggregate metrics file is derived from the official sample and contains
provenance, aggregate counts and scores only. `artifacts/demo_events.json` is
original fictional content, not extracted or modified BGL data.

## Retrieval status

On 2026-12-29 (IST), the full archive URL returned HTTP 403 in this execution
environment. The official GitHub sample was accessible and its pinned commit
download was byte-identical to the initially downloaded sample. No full-corpus
evaluation has occurred. The fetch command requires explicit mode, verifies the
specified checksum, then writes provenance on success. It does not silently
substitute the sample if full download is blocked.
