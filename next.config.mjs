// Modèle Railway (18/12/2026). « standalone » : un serveur autonome (.next/standalone/server.js) ; le Dockerfile y copie
// .next/static et public (sans eux, pages « nues »). Images non optimisées : l'optimiseur (Sharp) peut monter à 1,6-1,8 Go
// de mémoire sur Railway (forum Railway) et faire dépasser les 5 $ inclus.
/** @type {import('next').NextConfig} */
const config = {
  output: "standalone",
  poweredByHeader: false,
  images: { unoptimized: true },
};

export default config;
