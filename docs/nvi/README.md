# Nationale Verwijs Index (NVI)

This app is the implementation of the Nationale Verwijs Index (NVI) and is part of
the 'Generieke Functies, lokalisatie en addressering' project of the Ministry of Health,
Welfare and Sport of the Dutch government. This application is responsible for storing and
managing referrals of health data. Each referral creates a unique link between a pseudonymized patient,
a specific healthcare provider (identified by their URA number), and a particular care context.

## Usage

The application is a FastAPI application, so you can use the FastAPI documentation to see how to use the application.

## Getting started

See the [root README](../../README.md). This service runs on `http://localhost:8501`.

## Interface Definitions

See [interface definitions](interface-definitions/README.md)

## Models

```mermaid
---
title: Referral model in DB
---
erDiagram
    referrals {
        uuid id PK
        varchar pseudonym
        bpchar ura_number
        varchar source
        uuid key_id FK
        created_at timestamp 
    }
```

Explanation of fields:

- `pseudonym`: The pseudonym of the patient whose referral is being stored.
- `ura_number`: The URA number associated with healthcare provider that registered the referral.
