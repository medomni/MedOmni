# Build context: the repository root (docker build -f tools/perception/encoders/fundus-photography-2d/retfound-jsiec/Dockerfile .)
FROM python:3.11-slim@sha256:1042b61448fef4ba92d16a8c7eb4996d027568ce64792a7877fd88511e0af7c6 AS dependencies
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        torch==2.13.0 torchvision==0.28.0
RUN pip install --no-cache-dir pyyaml==6.0.2 pydicom==3.0.1 pillow==11.3.0 numpy==2.2.6 timm==1.0.29

# The published checkpoint also holds optimizer state (3.6 GB); only the model reaches the image.
FROM dependencies AS weights
COPY tools/perception/encoders/fundus-photography-2d/retfound-jsiec/assets/checkpoint.pth /tmp/checkpoint.pth
COPY tools/perception/encoders/fundus-photography-2d/retfound-jsiec/strip_checkpoint.py /tmp/
RUN python /tmp/strip_checkpoint.py /tmp/checkpoint.pth /tmp/model.pth

FROM dependencies
WORKDIR /app
COPY --from=weights /tmp/model.pth /opt/weights/model.pth
COPY tools/perception/encoders/fundus-photography-2d/retfound-jsiec/assets/models_vit.py tools/perception/encoders/fundus-photography-2d/retfound-jsiec/assets/LICENSE /opt/retfound/
ENV PYTHONPATH=/opt/retfound RETFOUND_HEAD_WEIGHTS=/opt/weights/model.pth

# The runtime (R-117) and the Core modules it uses (families, contracts, R-120), under /app/medomni.
RUN pip install --no-cache-dir pydantic==2.14.2
COPY src/medomni/__init__.py medomni/
COPY src/medomni/pipeline medomni/pipeline
COPY src/medomni/tools/__init__.py medomni/tools/
COPY src/medomni/tools/perception/__init__.py medomni/tools/perception/
COPY src/medomni/tools/perception/runtime medomni/tools/perception/runtime
COPY datasets/families datasets/families
# The encoder: its adapter, card and test data (test data travels with the image).
COPY tools/perception/encoders/fundus-photography-2d/retfound-jsiec/adapter.py tools/perception/encoders/fundus-photography-2d/retfound-jsiec/card.yaml ./
COPY tools/perception/encoders/fundus-photography-2d/retfound-jsiec/testdata ./testdata
ENV PYTHONPATH=/app:/opt/retfound MEDOMNI_ROOT=/app APP_DIR=/app DATA_ROOT=/data PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "medomni.tools.perception.runtime.serve", "serve"]
