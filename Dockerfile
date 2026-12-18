# Modèle « Site Next.js + équipe d'agents Claude Code » — Railway détecte ce Dockerfile et l'utilise.
# Étape 1 : construire.
FROM node:22-alpine AS construction
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Étape 2 : servir. Seul le serveur autonome part en production (petite image, peu de mémoire).
FROM node:22-alpine AS service
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
# Railway fournit PORT ; HOSTNAME=0.0.0.0 rend le serveur joignable par le proxy de Railway (sinon erreur 502).
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
COPY --from=construction /app/.next/standalone ./
COPY --from=construction /app/.next/static ./.next/static
COPY --from=construction /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
