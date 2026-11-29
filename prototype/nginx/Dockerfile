FROM nginxinc/nginx-unprivileged:1.27-alpine

# Official unprivileged image already runs as non-root user (uid 101) on port 8080
COPY --chown=101:101 default.conf /etc/nginx/conf.d/default.conf
COPY --chown=101:101 html /usr/share/nginx/html

EXPOSE 8080

