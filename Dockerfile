FROM python:3.12-slim

WORKDIR /script-generator



RUN pip install --upgrade "pip<24.1"
RUN pip install -r requirements.txt
#RUN python -m spacy download ru_core_news_sm
RUN pip cache purge

COPY . .



EXPOSE 9846

ENTRYPOINT ["entrypoint.sh"]
