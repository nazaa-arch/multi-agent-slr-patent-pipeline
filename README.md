# Multi-Agent Literature & Patent Review Pipeline

[![CI](https://github.com/nazaa-arch/multi-agent-slr-patent-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/multi-agent-slr-patent-pipeline/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Pipeline Python **zero-dependency** yang terinspirasi oleh **AgentSLR** untuk melakukan *Systematic Literature Review (SLR)* dan penapisan paten secara otomatis menggunakan arsitektur multi-agen, pelacakan alur **PRISMA**, resolusi konflik, dan antrean verifikasi **Human-in-the-Loop (HITL)**.

## Fitur Utama / Key Features
- **Deduplikasi Otomatis**: Menghapus duplikasi berdasarkan DOI/Nomor Paten serta normalisasi judul.
- **Dual-Agent Screening (`Screener-A-Strict` & `Screener-B-Recall`)**: Dua agen independen melakukan screening judul & abstrak dengan profil presisi dan recall berbeda.
- **Adjudicator Agent**: Menyelesaikan konflik keputusan antar screener dan meneruskan kasus ambigu/borderline ke antrean HITL.
- **Evidence Extractor**: Mengekstrak klaim utama dan topik kunci dari dokumen yang lolos tahap inklusi.
- **PRISMA Flow Counts & Export**: Menghasilkan ringkasan PRISMA (`identified -> duplicates_removed -> screened -> included / excluded / hitl`) serta file `hitl_review_queue.json`.

## Penggunaan / Usage
```bash
python -m slr_pipeline.cli \
  --input sample_data/records.json \
  --include "solid-state,electrolyte,battery" \
  --exclude "survey,editorial" \
  --min-year 2020 \
  --out-dir output
```

## Menjalankan Pengujian / Running Tests
```bash
python -m unittest discover -s tests -v
```

## License
MIT License - Copyright (c) 2026 Muhammad Naza Firmansyah
