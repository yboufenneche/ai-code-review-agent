FROM python:3.12-slim
WORKDIR /app
COPY agent agent
COPY prompts prompts
RUN useradd -m reviewer && chown -R reviewer /app
USER reviewer
CMD ["python", "-m", "agent.main"]
