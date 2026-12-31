# Build from the repository root, so the runtime and Core are in context:
#   docker build -f tools/perception/encoders/fundus-faf-mono8-2d/retinograd/Dockerfile -t <tag> .
FROM python:3.11-slim@sha256:1042b61448fef4ba92d16a8c7eb4996d027568ce64792a7877fd88511e0af7c6

# CPU wheels: much smaller than the CUDA ones, and deployment.yaml decides the
# device, not the image. torch 2.15.0 and torchvision 0.29.2 are what this image
# has run since timm first pulled them in from PyPI (R-171): installing them here,
# from the CPU index, keeps that version and leaves timm nothing to fetch. The
# adapter resizes with Pillow, not torchvision.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2

# timm supplies the inception_resnet_v2 architecture; the checkpoint supplies
# every weight in it, so nothing is ever downloaded at run time.
# pydicom and pillow are the family decoder's, not this model's: FAF arrives as
# a JPEG-compressed DICOM, and pillow is what pydicom decodes it with.
RUN pip install --no-cache-dir \
        timm==1.0.11 \
        pydicom==3.0.1 \
        pillow==11.0.0 \
        numpy==2.2.6 \
        pyyaml==6.0.2

# The weights come after the packages (R-171), so the package layers can be
# shared with other images. fetch_assets.py downloads 623 MiB and verifies every
# file against the sha256 the card publishes, so a build cannot ship an image
# whose card describes other weights. It is a file rather than a RUN heredoc
# because the classic builder accepts a heredoc, ignores its body, and reports
# success.
ENV RETINOGRAD_SOURCE=/opt/retinograd \
    RETINOGRAD_WEIGHTS=/opt/weights/FAF_inception_resenet_2Class_classification.pth
COPY tools/perception/encoders/fundus-faf-mono8-2d/retinograd/fetch_assets.py /tmp/
RUN python3 /tmp/fetch_assets.py \
    && rm /tmp/fetch_assets.py \
    && chmod -R a+rX /opt/weights /opt/retinograd

WORKDIR /app

# The runtime (R-117) and the Core modules it uses (families, contracts, R-120), under /app/medomni.
RUN pip install --no-cache-dir pydantic==2.14.2
COPY src/medomni/__init__.py medomni/
COPY src/medomni/pipeline medomni/pipeline
COPY src/medomni/tools/__init__.py medomni/tools/
COPY src/medomni/tools/perception/__init__.py medomni/tools/perception/
COPY src/medomni/tools/perception/runtime medomni/tools/perception/runtime
COPY datasets/families datasets/families
# The encoder: its adapter, card and test data (test data travels with the image).
COPY tools/perception/encoders/fundus-faf-mono8-2d/retinograd/adapter.py ./
COPY tools/perception/encoders/fundus-faf-mono8-2d/retinograd/card.yaml ./
COPY tools/perception/encoders/fundus-faf-mono8-2d/retinograd/testdata ./testdata
ENV PYTHONPATH=/app MEDOMNI_ROOT=/app APP_DIR=/app DATA_ROOT=/data PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "medomni.tools.perception.runtime.serve", "serve"]
