# Open Questions

Non-blocking open items tracked per spec §15:

1. **Gemini Model & Quota/Cost Limits**: Confirm production `LLM_MODEL` tier, per-day token budget, and fallback behavior when Gemini API quota is exhausted.
2. **Production Resume Storage**: Decide between local persistent volume vs. S3-compatible object storage (behind `FileStorage` port).
3. **CAPTCHA in Production**: Select provider (e.g., Turnstile/reCAPTCHA) to implement `BotVerifier` port in production.
4. **Data Retention & DPDP Act 2023 Review**: Define retention schedule for inactive accounts, interview transcripts, and audit logs, plus DPDP Act 2023 compliance sign-off.
5. **Backup RPO/RTO & Uptime**: Define PostgreSQL backup frequency, RPO/RTO targets, and SLA monitoring.
6. **Future Voice Integration**: Confirm STT provider and audio format constraints for `SpeechToText` port implementation.
