FROM node:20-alpine
WORKDIR /app
COPY client/package.json client/vite.config.ts /app/
RUN npm install
COPY client /app
EXPOSE 5173
CMD ["npm","run","dev","--","--host"]
