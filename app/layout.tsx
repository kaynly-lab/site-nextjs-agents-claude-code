import type { ReactNode } from "react";

export const metadata = {
  title: "Mon site",
  description: "Site Next.js déployé sur Railway, avec une équipe d'agents Claude Code.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: "0 auto", maxWidth: 720, padding: 24 }}>
        {children}
      </body>
    </html>
  );
}
