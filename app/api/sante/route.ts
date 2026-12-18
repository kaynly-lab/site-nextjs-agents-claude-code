// Point de santé : lu par le déploiement (bascule puis retour arrière si muet) et par la sonde de supervision.
// Il dit seulement « je réponds » et la version servie ; il ne lit aucune donnée et ne révèle rien.
export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ ok: true, version: process.env.KIT_VERSION ?? "inconnue" });
}
