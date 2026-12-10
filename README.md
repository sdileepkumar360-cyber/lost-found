# The Lost & Found Detective AI

A beginner-friendly Streamlit prototype that uses real SQLite storage, explainable similarity scoring, autonomous agent functions, private ownership checks and one-time QR recovery codes.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit. The application creates `lost_found.db` and preloads synthetic campus data on first run.

## Project files

- `app.py` — Streamlit interface and user workflow.
- `database.py` — SQLite schema and persistence.
- `matching.py` — image hash, text, location, category, date and characteristic scoring.
- `agents.py` — six specialized agents plus the orchestrator.
- `verification.py` — private answer checks and attempt limits.
- `recovery.py` — recovery codes and QR generation.
- `sample_data.py` — synthetic demo records.
- `.env.example` — optional AI provider configuration.

## Matching algorithm

The system starts with image 35%, description 25%, location 15%, category 10%, date/time 10% and distinguishing details 5%. If either photograph is missing, the image weight is redistributed proportionally across available factors. Scores are heuristic similarity scores, not probabilities of ownership.

| Score | Label |
|---|---|
| 80–100% | High Match |
| 60–79% | Medium Match |
| Below 60% | Low Match |

The final score is capped at 25% when a found report predates the lost report.

## Agent architecture

```text
Report -> Orchestrator -> Vision Detective -> fingerprint
                       -> Smart Matching -> ranked matches
                       -> Ownership Verification -> private checks
                       -> Notification -> in-app alert
                       -> Recovery Coordination -> approval + QR
```

Every agent writes real application actions and timestamped activity logs. The optional AI provider is not required; the current version uses a perceptual image hash, TF-IDF text similarity and deterministic rule-based extraction.

## Three-minute demo

1. Open **Potential Matches** and show the wallet candidate.
2. Open **Verification** and enter `dark green`, `tiny mountain sticker`, `A.K.`.
3. Open **Secure Recovery**, create the request, approve it as admin, and confirm the displayed code.
4. Open **Analytics** and **Admin** to show updated statistics and agent logs.

For a negative case, enter mismatching answers. The system marks the claim disputed rather than declaring fraud.

## Security limitations

This is a hackathon prototype. Demo accounts are not production authentication. Confidential details are excluded from public report views but remain in the local database. Production deployment should add authenticated roles, encrypted secrets, server-side upload scanning, rate limits, HTTPS and audited administrator actions. Never upload real identity documents or sensitive personal data.

## Presentation script

"Lost & Found Detective AI turns a simple listing into an investigation. When a report arrives, our Vision Detective creates a fingerprint, the Matching Agent ranks candidates with an explainable score, and the Verification Agent checks private details without revealing answers. The Recovery Agent then coordinates a public handover and uses a one-time QR code. We use actual SQLite records and deterministic algorithms, so the demo is reliable without paid APIs."

## Judge questions

1. **Why AI?** It extracts useful patterns and ranks candidates instead of relying only on keyword lists.
2. **Is the score a probability?** No; it is a heuristic similarity score.
3. **How does it protect privacy?** Confidential details are stored separately and never shown publicly.
4. **What if there is no photo?** The image weight is redistributed among the remaining factors.
5. **How is a fake claim detected?** Private answers are compared; mismatches trigger review.
6. **Does one wrong answer prove fraud?** No; it creates a disputed case for review.
7. **How is the QR code secure?** It is random, single-use and only accepted after approval.
8. **Can it reuse a completed code?** No; completion changes the database status.
9. **Why SQLite?** It is local, free and suitable for a hackathon prototype.
10. **How are locations handled?** Exact matches, known campus aliases and shared words are scored.
11. **What happens with impossible dates?** The score is capped and the issue is explained.
12. **Does it use a real AI model?** The current demo uses deterministic algorithms; a multimodal provider can be added later.
13. **How does the app scale?** Replace SQLite with PostgreSQL and run agents asynchronously.
14. **What about multilingual reports?** Add translation and multilingual embeddings.
15. **What is the next feature?** Trusted campus partners and real-time notifications.

## Future enhancements

- Gemini or other multimodal image understanding.
- Multilingual embeddings and translation.
- Geospatial maps and route-based proximity.
- Push notifications and email alerts.
- Production authentication and encrypted database fields.
- Asynchronous agent workers and cloud storage.
