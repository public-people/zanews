FROM python:3.14-slim

ENV PYTHONUNBUFFERED 1

# Copy, then install requirements before copying rest for a requirements cache layer.
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements.txt

COPY . /app

# Run as the host user's UID/GID (set via compose build args) so that the
# container user owns bind-mounted files and the host user owns files created
# by the container. See the cookiecutter-django-dokku README.
ARG USER_ID=1001
ARG GROUP_ID=1001

RUN addgroup --gid $GROUP_ID --system django \
    && adduser --system --home /home/django --uid $USER_ID --gid $GROUP_ID django \
    && chown -R django:django /app
USER django

WORKDIR /app

EXPOSE 5000
CMD /app/bin/start.sh
