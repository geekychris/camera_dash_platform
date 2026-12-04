FROM node:20-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/templates/default.conf.template
# Substitute only our variables so nginx vars ($host, $http_upgrade) survive.
ENV NGINX_ENVSUBST_FILTER=CAMERA_DASH_
EXPOSE 80
