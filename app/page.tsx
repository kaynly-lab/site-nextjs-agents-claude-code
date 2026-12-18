// Page d'accueil de départ : remplacez-la par la vôtre (demandez-le à Claude Code). Le marqueur data-kit="accueil" sert
// aux vérifications : gardez-le, ou changez-le partout en même temps.
export default function Accueil() {
  return (
    <main data-kit="accueil">
      <h1>Votre site est en ligne</h1>
      <p>
        Il tourne sur Railway, en HTTPS. Pour le modifier, ouvrez son dépôt avec Claude Code et dites ce que vous voulez :
        lisez <code>PREMIERS-PAS.md</code>.
      </p>
      <p lang="en">
        Your site is live on Railway, over HTTPS. To change it, open its repository with Claude Code and say what you
        want: read <code>PREMIERS-PAS.md</code>.
      </p>
    </main>
  );
}
