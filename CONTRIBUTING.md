# Contributing

Thanks for helping improve AI QA Agent!

1. Fork the repo and create a branch: `git checkout -b feature/my-check`
2. Add your check in `auditor.py` (keep it dependency-free if possible;
   Playwright features must degrade gracefully when no browser is installed).
3. Test it: `python3 auditor.py https://example.com`
4. Open a pull request describing the check and an example finding.

Good first contributions: new checks (SEO, security headers, performance),
report themes, translations, and tests.
