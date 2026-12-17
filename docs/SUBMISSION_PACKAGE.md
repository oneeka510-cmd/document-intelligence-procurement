# Assignment Submission Package

## Submission summary

Document Intelligence is a working AI-powered procurement prototype covering both requested assignment tasks.

| Assignment requirement | Submitted evidence |
|---|---|
| Working application or prototype | FastAPI application with a professional HTML, CSS, and JavaScript interface |
| Application demonstration | [Recorded project demonstration](../Document_Intelligence_Project_Demo.mp4) |
| Source code or repository | Complete application source in this repository |
| Technical architecture | [Technical Architecture](ARCHITECTURE.md) |
| Deployment instructions | [Deployment Instructions](DEPLOYMENT.md) |
| Sample outputs | [Sample Inputs and Outputs](SAMPLE_OUTPUTS.md) |
| Supporting documentation | This submission guide, README, sample documents, API schemas, and automated tests |

## Task 1 coverage

The Project Intelligence workflow processes a technical-requirements document, BOQ spreadsheet, and two vendor quotations. It:

- performs techno-commercial evaluation;
- compares technical specifications;
- identifies discrepancies and missing information;
- reconciles BOQ quantities and scope;
- highlights potential cost-optimisation opportunities;
- produces vendor-specific follow-up questions;
- generates a concise structured report.

## Task 2 coverage

The cross-functional solution addresses finance and procurement control by comparing a purchase order with a supplier invoice. It detects reference, quantity, pricing, tax, and total mismatches and generates a structured control report.

## Recommended reviewer journey

1. Watch the project demonstration.
2. Review the two workflow descriptions in the README.
3. Open the sample PDF outputs.
4. Review the architecture and reliability boundaries.
5. Follow the deployment instructions if a live evaluation is required.

## Prototype status

The application has been exercised locally with both fictional workflows. The service exposes a health endpoint, serves the browser interface, displays structured results, and returns downloadable PDF reports.

## Responsible-use position

The system supports procurement and finance reviewers. It does not automatically approve a vendor, award a contract, or release a payment. All conclusions remain subject to human review.
