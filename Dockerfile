FROM python:3.11-slim

RUN useradd --create-home --uid 1000 user
WORKDIR /home/user/app
COPY app/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user abkit abkit
COPY --chown=user app app
COPY --chown=user configs configs
COPY --chown=user data/demo data/demo
COPY --chown=user .streamlit .streamlit

USER user
EXPOSE 7860
CMD ["streamlit", "run", "app/streamlit_app.py", "--server.port=7860", "--server.address=0.0.0.0"]
