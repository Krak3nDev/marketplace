# The profiler as a sidecar: it joins the API container's PID namespace (docker run --pid=container:t5-api
# --cap-add SYS_PTRACE), so the production image stays as it is (no py-spy, no extra capability).
FROM python:3.12-slim
RUN pip install --no-cache-dir py-spy==0.4.1
ENTRYPOINT ["py-spy"]
