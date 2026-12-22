# CPU-only replay of the published numeric evidence; no model or structure files.
FROM python@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /audit
COPY skills/ skills/
COPY evaluation/ evaluation/
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1
RUN ["python", "evaluation/verify.py"]
CMD ["python", "evaluation/report.py", "--official"]
