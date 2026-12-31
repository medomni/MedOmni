FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl jq tmux ffmpeg && rm -rf /var/lib/apt/lists/*
# The signal and statistics packages of the authors' environment, at the versions in their uv.lock.
RUN pip install --no-cache-dir numpy==2.3.5 pandas==2.3.3 scipy==1.16.3 scikit-learn==1.7.2 statsmodels==0.14.6 \
    matplotlib==3.10.7 seaborn==0.13.2 pillow==12.0.0 librosa==0.11.0 soundfile==0.13.1 mne==1.11.0 neurokit2==0.2.12 \
    yasa==0.6.5 heartpy==1.2.7 biosppy==2.2.4 pywavelets==1.9.0 xgboost==3.1.2 vitaldb==1.5.8 openpyxl==3.1.5 \
    tabulate==0.9.0 json-repair==0.54.2
WORKDIR /workspace
RUN mkdir output
# This question comes with no files.
