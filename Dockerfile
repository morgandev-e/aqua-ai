# Aqua Core on a Hugging Face Docker Space (free cpu-basic). Secrets arrive as runtime env vars; none are baked in.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# Hugging Face runs Spaces as uid 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH
WORKDIR /home/user/app
COPY --chown=user requirements-space.txt .
RUN pip install --user -r requirements-space.txt
COPY --chown=user . .
EXPOSE 7860
CMD ["bash", "scripts/hf_entrypoint.sh"]
