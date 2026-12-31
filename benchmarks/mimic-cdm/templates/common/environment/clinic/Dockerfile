FROM python:3.10-slim
RUN pip install --no-cache-dir "pydantic==1.10.14" "numpy==1.26.0" "pandas==2.1.1" "thefuzz==0.20.0" "rapidfuzz==3.6.1" "nltk==3.8.1" "langchain==0.0.302" "setuptools<81"
RUN python -c "import urllib.request as u,zipfile,io;[zipfile.ZipFile(io.BytesIO(u.urlopen('https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/'+p+'.zip').read())).extractall('/usr/share/nltk_data/'+p.split('/')[0]) for p in ('corpora/stopwords','tokenizers/punkt','taggers/averaged_perceptron_tagger')]"
COPY . /app
RUN mkdir -p /record
WORKDIR /record
CMD ["python", "/app/server.py"]
