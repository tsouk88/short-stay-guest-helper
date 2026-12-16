FROM node:24-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Next.js fixes the /api rewrite target at build time, so the address is a build argument.
ARG API_URL=http://api:8000
ENV API_URL=$API_URL
RUN npm run build
CMD ["npm", "start"]
