# The authors' viewer (OHIF with their extension), image server, image service and controller, from their repository at one commit.
FROM alpine@sha256:5b10f432ef3da1b8d4c7eb6c487f2f5a8f096bc91145e68878dd4a5019afde11 AS authors
ADD --checksum=sha256:0dd996944e616d315c6a00226b6bfff8071f82ce2673efd39226d828e5339fd0 https://github.com/Luab/ABRA/archive/688814615dc368a66276798cb864fe9a587d7e6c.tar.gz /repo.tar.gz
RUN mkdir /repo && tar -xzf /repo.tar.gz -C /repo --strip-components=1

# as their Dockerfile.agent builds it
FROM node:20-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0 AS viewer
RUN apt-get update && apt-get install -y git ca-certificates python3 make g++ --no-install-recommends && rm -rf /var/lib/apt/lists/*
WORKDIR /build
RUN git clone --depth 1 --branch v3.9.0 https://github.com/OHIF/Viewers.git ohif && test "$(git -C ohif rev-parse HEAD)" = 54d4eabf03a299bd379f6b8edf10a93b724cd577
WORKDIR /build/ohif
RUN yarn install --frozen-lockfile
COPY --from=authors /repo/extensions/agent ./extensions/agent
COPY --from=authors /repo/extensions/agent-chat ./extensions/agent-chat
COPY --from=authors /repo/modes/agent ./modes/agent
RUN yarn cli link-extension /build/ohif/extensions/agent && yarn cli link-extension /build/ohif/extensions/agent-chat && yarn cli link-mode /build/ohif/modes/agent
RUN yarn build
COPY --from=authors /repo/server /server
RUN cd /server && PUPPETEER_SKIP_DOWNLOAD=true yarn install --production --frozen-lockfile

FROM jodogne/orthanc-plugins:1.12.11@sha256:e7bffe0351cd391eacab8e78098e236efe6cafed987830e9b462b2050a0eae4a
RUN apt-get update && apt-get install -y --no-install-recommends nginx chromium ca-certificates python3-venv wget && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /venv && /venv/bin/pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0 httpx==0.28.1 pydicom==3.0.1 numpy==2.2.6 pillow==11.1.0 requests==2.32.3 pyyaml==6.0.2 shapely==2.0.7
COPY --from=viewer /usr/local/bin/node /usr/local/bin/node
COPY --from=viewer /build/ohif/platform/app/dist /var/www/html
COPY --from=viewer /server /app/server
COPY --from=authors /repo/configs/app.config.js /var/www/html/app-config.js
COPY --from=authors /repo/configs/nginx/nginx.conf /etc/nginx/nginx.conf
COPY --from=authors /repo/orthanc/orthanc.json /etc/orthanc/orthanc.json
COPY --from=authors /repo/scripts/docker-entrypoint.sh /app/entrypoint.sh
COPY --from=authors /repo/preprocessor /preprocessor
COPY --from=authors /repo/src /authors/src
# Their services listen on every address. Here the agent shares the network, and the image server holds the marks it is asked to make,
# so each listens only inside this container.
RUN sed -i 's/listen 3000;/listen 127.0.0.1:3000;/' /etc/nginx/nginx.conf && sed -i "s/app.listen(PORT, /app.listen(PORT, '127.0.0.1', /" /app/server/index.js \
 && sed -i 's/"RemoteAccessAllowed": true/"RemoteAccessAllowed": false/; s/"DicomServerEnabled": true/"DicomServerEnabled": false/' /etc/orthanc/orthanc.json \
 && grep -q 127.0.0.1:3000 /etc/nginx/nginx.conf && grep -q "PORT, '127.0.0.1'" /app/server/index.js && test $(grep -c 'Allowed": false\|Enabled": false' /etc/orthanc/orthanc.json) = 3
ENV AGENT_SERVICE_ENABLED=true VIEWER_URL=http://127.0.0.1:3000 AGENT_SERVER_PORT=4000 PUPPETEER_NO_SANDBOX=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    ORTHANC_URL=http://127.0.0.1:8042 PYTHONPATH=/authors PYTHONDONTWRITEBYTECODE=1
COPY desk.py serve.py /
ENTRYPOINT []
CMD ["/venv/bin/python", "-u", "/serve.py"]
