# ──────────────────────────────────────────────────────────────
# Frontend Dockerfile — React + Vite (multi-stage)
# Stage 1: Build the React app
# Stage 2: Serve static files with Nginx
# ──────────────────────────────────────────────────────────────

# ── Build stage ─────────────────────────────────────────────────
FROM node:20-alpine AS build

WORKDIR /app

# Install dependencies (cached layer)
COPY package.json package-lock.json* ./
RUN npm ci

# Copy source and build
COPY . .
RUN npm run build

# ── Production stage ────────────────────────────────────────────
FROM nginx:1.25-alpine

# Copy built React assets into Nginx
COPY --from=build /app/dist /usr/share/nginx/html

# Copy custom Nginx config for SPA routing
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
