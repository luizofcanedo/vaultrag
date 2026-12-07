# Information Security & NDA Policy

**Document Owner:** Chief Information Security Officer (CISO)
**Effective Date:** January 1, 2026
**Classification:** Public (All Northstar Manufacturing Employees)

## 1. Data Classification Tiers

Northstar Manufacturing classifies all corporate information into four mandatory tiers. Every employee is responsible for handling data according to its assigned label:

- **Public:** Approved external communications, published safety brochures, and general company handbooks available to all staff.
- **Internal:** Operational procedures, cross-team roadmaps, and standard templates intended for employees and bound contractors.
- **Confidential:** Department-restricted pricing schedules, gross margin analyses, customer contracts, and source code repositories.
- **Restricted:** Regulated financial filings, M&A term sheets, cryptographic signing keys, and employee personally identifiable information (PII).

## 2. Authentication and Endpoint Standards

All corporate applications, including VaultRAG, ERP systems, and source control, require single sign-on (SSO) with phishing-resistant multi-factor authentication (FIDO2 hardware key or platform passkey). Passwords for break-glass service accounts must be at least 20 characters and stored exclusively in the corporate password vault.

Company laptops must maintain full-disk encryption (FileVault or BitLocker), automatic screen lock after 5 minutes of inactivity, and managed endpoint detection agents.

## 3. Non-Disclosure Agreements (NDAs)

Before sharing any Internal or Confidential technical drawings, CAD schematics, or commercial proposals with an external vendor or prospect, a mutually executed Standard Mutual NDA must be logged in Legal's contract repository.

- Mutual NDAs remain in effect for 3 years from signature, with confidentiality obligations surviving for 5 years.
- Any modification to the limitation of liability or residual knowledge clauses requires written approval from General Counsel.

## 4. Acceptable AI & Knowledge Base Usage

Employees must never paste Confidential or Restricted Northstar data into unapproved consumer AI chatbots. All AI-assisted document search and drafting must run through approved private enterprise platforms such as VaultRAG, where department-level access controls and immutable audit logging are enforced.

## 5. Security Incident Reporting

Suspected phishing emails, lost devices, or unauthorized data exposure must be reported to `security@northstar.demo` or the `#security-response` hotline within **1 hour of discovery**. Employees who report potential incidents in good faith are protected under our blameless reporting charter.
