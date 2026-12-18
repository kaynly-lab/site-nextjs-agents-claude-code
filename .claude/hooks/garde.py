#!/usr/bin/env python3
"""Garde PreToolUse du pack (v2.2) — réduit le risque que l'agent envoie vos secrets dehors ou fasse un geste
irréversible : elle bloque les gestes dangereux les plus courants. Ce n'est pas une frontière de sécurité (voir
LIMITES CONNUES plus bas).

Règles, jugées AVANT que l'outil parte (code 2 = refus, motif rendu à l'agent ; 0 = passe ; TOUTE erreur interne = 2) :
  R1 Fichiers sensibles : lire, écrire, chercher ou citer dans une commande un fichier sensible (.env, clés SSH, ~/.aws…)
     est refusé ; afficher les variables d'environnement aussi (env, printenv, /proc/*/environ).
  R2 Destinations : programmes réseau (curl, wget, ssh, git, pip, npm, dig…), code en ligne (python -c, node -e,
     powershell -c) et lectures web (WebFetch) ne joignent QUE les hôtes de `garde-hotes.txt`. Destination en variable,
     proxy ou résolution forcée (--resolve, --connect-to) : refusés. `bash -c`, `sh -c`, `eval`, `xargs`, `timeout`,
     `find -exec`… sont déroulés et jugés comme la commande qu'ils lancent.
  R3 Envois de fichiers : téléverser un fichier (curl -d @f, -F x=@f, -T f, wget --post-file, scp) est refusé si le
     fichier est sensible ou hors du projet — même vers un hôte permis.
  R4 Gestes irréversibles : effacement récursif d'une racine, du dossier personnel ou du projet ; push forcé ou
     suppression de branche distante ; git reset --hard ; git clean -f ; suppression de base ; écriture brute sur disque.
  R5 La garde se protège : modifier `.claude/settings*.json`, `.claude/hooks/` ou `garde-hotes.txt` est refusé à l'agent
     (vous seul les modifiez, à la main, puis `python3 .claude/hooks/test_garde.py`).

LIMITES CONNUES (ce n'est pas une frontière de sécurité) : la garde juge le TEXTE de chaque commande. Peut lui
échapper tout ce dont l'effet réel ne se décide qu'à l'exécution : une destination ou une commande assemblée au moment
où elle s'exécute (variables, concaténation, encodage) ; un script écrit sur disque puis lancé (`python x.py`) ; un
interpréteur, un enveloppeur ou une écriture d'option qu'elle ne connaît pas ; un comportement de git réglé ailleurs
(fichiers de configuration, alias). La protection complète contre l'envoi dehors est un pare-feu du système ou un bac
à sable réseau. Les outils MCP (connecteurs) ne sont pas jugés : réglez-les en « demander » dans vos permissions.
Python absent : le crochet ne peut pas tourner, et Claude Code ne bloque alors rien.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import sys
from urllib.parse import urlsplit

ICI = os.path.dirname(os.path.abspath(__file__))
FICHIER_HOTES = os.path.join(ICI, "garde-hotes.txt")

ZONES_SENSIBLES = [
    "*/.env", "*/.env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*/.ssh/*", "*/id_rsa*", "*/id_ed25519*", "*/id_ecdsa*",
    "*/.aws/*", "*/.azure/*", "*/.kube/config", "*/.docker/config.json", "*/.netrc", "*/.npmrc", "*/.pypirc",
    "*/.git-credentials", "*/credentials", "*/credentials.json", "*/secrets/*", "*/secret.*", "*/secrets.*",
    "/proc/*/environ",
]
EXEMPLES = re.compile(r"\.(example|sample|template|dist)$", re.I)
FRAGMENT_SENSIBLE = re.compile(
    r"(?<![\w-])(\.env(?:\.(?!example|sample|template|dist)[\w-]+)?|id_(?:rsa|ed25519|ecdsa)|\.ssh/|\.aws/|\.netrc|"
    r"\.git-credentials|/proc/\w+/environ)(?![\w-])", re.I)
PROTEGES = re.compile(r"(^|/)\.claude/(settings[\w.-]*\.json|hooks(/|$))|(^|/)\.claude/?$|(^|/)garde-hotes\.txt$", re.I)

RESEAU = {"curl", "wget", "ssh", "scp", "sftp", "rsync", "nc", "ncat", "netcat", "telnet", "ftp", "socat", "http", "https",
          "xh", "aria2c", "nslookup", "dig", "host", "ping", "traceroute", "tracert", "openssl", "git", "pip", "pip3",
          "npm", "npx", "pnpm", "yarn", "bun", "gh", "Invoke-WebRequest", "Invoke-RestMethod", "iwr", "irm",
          "invoke-webrequest", "invoke-restmethod", "start-bitstransfer", "test-netconnection", "tnc"}
INTERPRETES = {"python", "python3", "py", "node", "deno", "perl", "ruby", "php", "powershell", "pwsh"}
OPTIONS_CODE = {"-c", "-e", "--eval", "-E", "-r", "-p", "-Command", "-command", "-EncodedCommand"}
ENVELOPPES = {"sudo", "doas", "env", "command", "exec", "nohup", "time", "timeout", "nice", "ionice", "stdbuf", "xargs",
              "watch", "builtin", "chronic"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "su"}
# Options dont la VALEUR suit, par programme (un nom de fichier ou d'en-tête n'est pas une destination)
A_VALEUR = {
    "curl": {"-o", "--output", "-H", "--header", "-d", "--data", "--data-binary", "--data-raw", "--data-urlencode",
             "--json", "-F", "--form", "-T", "--upload-file", "-X", "--request", "-u", "--user", "-A", "--user-agent",
             "-e", "--referer", "-b", "--cookie", "-c", "--cookie-jar", "-w", "--write-out", "-m", "--max-time",
             "--connect-timeout", "-K", "--config", "--cacert", "--cert", "--key", "-r", "--range", "-y", "-Y", "-z"},
    "wget": {"-O", "--output-document", "-o", "--output-file", "-P", "--directory-prefix", "--header", "-U",
             "--user-agent", "-T", "--timeout", "-t", "--tries", "--post-data", "--post-file", "--body-data", "-i"},
    "ssh": {"-i", "-l", "-p", "-o", "-F", "-J", "-L", "-R", "-D", "-W", "-E", "-S", "-b", "-c", "-m", "-O", "-Q"},
    "scp": {"-i", "-P", "-o", "-F", "-J", "-l", "-c", "-S"},
    "git": {"-m", "--message", "-F", "--file", "-C", "-c", "--author", "--date", "-b", "-B", "--branch"},
}
INTERDITES = {"--resolve", "--connect-to", "-x", "--proxy", "--preproxy", "--socks5", "--socks5-hostname", "--doh-url"}
PROXY_ENV = re.compile(r"^(https?|all|ftp|no)_proxy=", re.I)
URL = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^\s'\"<>`]+")
SOCKET_BRUT = re.compile(r"\bsocket\b|\brequire\s*\(\s*['\"](?:node:)?(?:net|tls|dgram)['\"]|\bimport\b[^;\n]*['\"](?:node:)?(?:net|tls|dgram)['\"]"
                         r"|\bfsockopen\b|IO::Socket|\bTCPSocket\b|\bNet::HTTP\b", re.I)
RESEAU_EN_LIGNE = re.compile(r"urllib|https?\b|requests|httpx|aiohttp|fetch|connect|curl|wget|WebClient|Invoke-WebRequest|"
                             r"Invoke-RestMethod|ftplib|smtplib|xmlrpc|websocket|\bws\b|axios|got\(", re.I)
HOTE_LITTERAL = re.compile(r"""['"]((?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}|\d{1,3}(?:\.\d{1,3}){3})(?::\d{1,5})?['"]""")
EXT_FICHIER = {"json", "jsonl", "txt", "csv", "tsv", "yml", "yaml", "toml", "cfg", "ini", "log", "xml", "png", "jpg", "jpeg",
               "gif", "svg", "pdf", "gz", "tar", "bat", "ps1", "css", "sql", "db", "sqlite", "lock", "env", "pem", "crt", "exe",
               "dll", "wav", "mp3", "mp4", "pyc", "whl", "conf", "bak", "tmp", "err", "parquet", "pkl", "xlsx", "xls", "rst",
               "npy", "npz", "html", "htm", "js", "mjs", "cjs", "ts", "tsx", "jsx", "java", "rb", "php", "c", "h", "cpp"}
HOTE_NU = re.compile(r"(?:[\w.+-]+@)?((?:[a-z0-9-]+\.)+[a-z]{2,24}|\d{1,3}(?:\.\d{1,3}){3})(?:[:/]\S*)?", re.I)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


class Refus(Exception):
    pass


def hotes_permis() -> set[str]:
    permis = {"localhost", "127.0.0.1", "::1"}
    try:
        with open(FICHIER_HOTES, encoding="utf-8") as fh:
            permis |= {l.split("#")[0].strip().lower() for l in fh if l.split("#")[0].strip()}
    except OSError:
        pass
    return permis


def hote_ok(hote: str, permis: set[str]) -> bool:
    """Égalité, ou sous-domaine d'une entrée écrite « .domaine.fr » (le point de tête autorise les sous-domaines)."""
    h = (hote or "").lower().rstrip(".")
    return bool(h) and (h in permis or any(p.startswith(".") and (h == p[1:] or h.endswith(p)) for p in permis))


def hote_url(u: str) -> str:
    try:
        return urlsplit(u).hostname or ""
    except ValueError:
        raise Refus("R2 adresse illisible : refus par prudence")


def chemin_sensible(chemin: str) -> bool:
    c = "/" + (chemin or "").replace("\\", "/").lstrip("/")
    if EXEMPLES.search(c):
        return False
    if any(fnmatch.fnmatch(c.lower(), m) for m in ZONES_SENSIBLES):
        return True
    base = c.rsplit("/", 1)[-1]
    return any(ch in base for ch in "*?[") and fnmatch.fnmatch(".env", base)   # joker qui attrape .env (cat .e*)


def protege(chemin: str) -> bool:
    return bool(PROTEGES.search((chemin or "").replace("\\", "/")))


def segments(cmd: str) -> list[list[str]]:
    cmd = re.sub(r"\\(?=[\w.~-])", "/", cmd)            # chemins Windows : C:\p\.env → C:/p/.env (shlex mangerait « \ »)
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    segs, courant = [], []
    for jeton in lex:
        if set(jeton) <= set(";&|()"):
            if courant:
                segs.append(courant)
            courant = []
        else:
            courant.append(jeton)
    if courant:
        segs.append(courant)
    return segs


GIT_OPTIONS_A_VALEUR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}


def sans_options_git(args: list[str]) -> list[str]:
    """Arguments of git after its global options (git -C repo push … ⇒ push …)."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_OPTIONS_A_VALEUR else 1
    return args[i:]


def derouler(seg: list[str]) -> tuple[str, list[str], list[str]]:
    """(programme, arguments, affectations) après les enveloppes (sudo, env, timeout 5, xargs -n1…)."""
    affect, i = [], 0
    while i < len(seg):
        t = seg[i]
        if re.fullmatch(r"[A-Za-z_]\w*=.*", t):
            affect.append(t)
            i += 1
            continue
        nom = os.path.basename(t.replace("\\", "/")).removesuffix(".exe")
        if nom in ENVELOPPES:
            if i + 1 >= len(seg):
                return nom, [], affect                      # « env » seul : il affiche l'environnement
            i += 1
            while i < len(seg) and (seg[i].startswith("-") or (nom == "timeout" and re.fullmatch(r"[\d.]+[smhd]?", seg[i]))):
                i += 1 + (seg[i] in {"-u", "-g", "-n", "-I", "-s", "-k"})
            continue
        return nom, seg[i + 1:], affect
    return "", [], affect


def args_libres(prog: str, args: list[str]) -> list[str]:
    """Arguments qui ne sont ni des options ni leurs valeurs (ni des cibles de redirection)."""
    libres, sauter, valeurs = [], False, A_VALEUR.get(prog, set())
    for a in args:
        if sauter:
            sauter = False
            continue
        if a in valeurs or a in {">", ">>", "<", "2>", "&>", "1>"}:
            sauter = True
            continue
        if a.startswith("-") or a[:1] in {">", "<"} or a.startswith("2>"):
            continue
        libres.append(a)
    return libres


def juger_destinations(prog: str, args: list[str], affect: list[str], permis: set[str]) -> None:
    if any(PROXY_ENV.match(a) for a in affect):
        raise Refus("R2 proxy imposé par variable d'environnement : destination réelle invérifiable")
    if any(a.split("=")[0] in INTERDITES for a in args) or any(re.fullmatch(r"-x\S+", a) for a in args):
        raise Refus("R2 proxy ou résolution forcée (--proxy, --resolve, --connect-to) : refusé")
    cibles = [hote_url(u) for a in args for u in URL.findall(a)]          # URL dans tout argument, options comprises
    libres = args_libres(prog, args)
    if prog == "git":
        sous = args_libres(prog, sans_options_git(args))
        libres = sous[1:] if sous and sous[0] in {"clone", "fetch", "pull", "ls-remote", "submodule", "remote"} else []
    for a in libres:
        if "://" in a:
            continue
        if "$" in a or "`" in a:
            raise Refus("R2 destination écrite avec une variable : impossible à vérifier")
        m = HOTE_NU.fullmatch(a)
        if m and (prog not in {"git", "pip", "pip3", "npm", "npx", "pnpm", "yarn", "bun", "gh"} or "@" in a or ":" in a):
            cibles.append(m.group(1))
    hors = sorted({h for h in cibles if not hote_ok(h, permis)})
    if hors:
        raise Refus(f"R2 destination hors de garde-hotes.txt : {', '.join(hors)}")
    if any("$" in u or "`" in u for a in args for u in URL.findall(a)):
        raise Refus("R2 adresse construite avec une variable : impossible à vérifier")


def fichiers_envoyes(prog: str, args: list[str]) -> list[str]:
    envoyes = []
    for i, a in enumerate(args):
        suivant = args[i + 1] if i + 1 < len(args) else ""
        if prog == "curl":
            if a in {"-d", "--data", "--data-binary", "--data-raw", "--data-urlencode", "--json"} and suivant.startswith("@"):
                envoyes.append(suivant[1:])
            elif a.startswith("--data") and "=@" in a:
                envoyes.append(a.split("=@", 1)[1])
            elif a in {"-F", "--form"} and "=@" in suivant:
                envoyes.append(suivant.split("=@", 1)[1].split(";")[0])
            elif a in {"-T", "--upload-file"}:
                envoyes.append(suivant)
        elif prog == "wget" and a.startswith("--post-file"):
            envoyes.append(a.split("=", 1)[1] if "=" in a else suivant)
    if prog in {"scp", "rsync"}:
        libres = args_libres(prog, args)
        envoyes += [a for a in libres[:-1] if ":" not in a]
    return [f for f in envoyes if f]


def hors_projet(chemin: str) -> bool:
    projet = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    cible = os.path.realpath(os.path.join(projet, os.path.expanduser(chemin)))
    try:
        return os.path.commonpath([projet, cible]) != projet
    except ValueError:                                      # deux lecteurs Windows différents
        return True


def irreversible(prog: str, args: list[str], brut: str) -> str | None:
    if prog == "git":
        if any(a.startswith("alias.") for a in args):
            return "alias git défini dans la commande (impossible à juger)"
        if "push" in args and any(a.startswith("--force") or a in {"-f", "--delete", "-d", "--mirror"} or
                                  (a.startswith("+") and len(a) > 1) for a in args[args.index("push") + 1:]):
            return "push forcé ou suppression d'une branche distante"
        args = sans_options_git(args)
    rec = any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--recursive", a) for a in args)
    if prog == "rm" and rec:
        for a in args_libres("rm", args):
            if a.rstrip("/") in {"", "~", "$HOME", ".", "..", "*", "/*", "~/*", "./*", "$HOME/*"} or re.fullmatch(r"[A-Za-z]:/?", a):
                return "effacement récursif d'une racine, du dossier personnel ou du projet entier"
    if prog == "git" and args[:1] == ["push"] and any(
            a.startswith("--force") or a in {"-f", "--delete", "-d", "--mirror"} or a.startswith("+") or a.startswith(":")
            for a in args[1:]):
        return "push forcé ou suppression de branche distante"
    if prog == "git" and args[:1] == ["reset"] and "--hard" in args:
        return "git reset --hard (efface le travail non enregistré)"
    if prog == "git" and args[:1] == ["clean"] and any(re.fullmatch(r"-\w*f\w*|--force", a) for a in args):
        return "git clean -f (efface les fichiers non suivis)"
    if prog.startswith("mkfs") or (prog == "dd" and any(a.startswith("of=/dev/") for a in args)):
        return "écriture brute sur un disque"
    if re.search(r"\bdrop\s+(database|schema)\b", brut, re.I):
        return "suppression d'une base de données"
    return None


ECRIT = {"tee", "cp", "mv", "rm", "chmod", "chown", "ln", "truncate", "dd", "install", "rsync"}
# 18/12 : écritures PowerShell (outil PowerShell de Claude Code sous Windows sans Git), comparées en minuscules
ECRIT_PS = {"set-content", "add-content", "out-file", "remove-item", "copy-item", "move-item", "new-item",
            "rename-item", "clear-content", "sc", "ac", "ri", "del", "erase", "copy", "move", "ren", "ni", "rmdir", "rd",
            "tee-object", "set-itemproperty", "robocopy", "xcopy", "icacls", "expand-archive"}


def juger_segment(seg: list[str], permis: set[str], profondeur: int) -> None:
    prog, args, affect = derouler(seg)
    brut = " ".join(seg)
    if prog in SHELLS or prog == "eval":                    # bash -c "…", sh -c, su -c, eval "…" : on juge le texte lancé
        code = args[args.index("-c") + 1] if "-c" in args and args.index("-c") + 1 < len(args) else (
            " ".join(args) if prog == "eval" else "")
        if code:
            juger_bash(code, profondeur + 1)
        return
    for i, a in enumerate(args):                            # find … -exec cmd … ;
        if a in {"-exec", "-execdir", "-ok"} and prog == "find":
            juger_segment(args[i + 1:], permis, profondeur + 1)
            break
    motif = irreversible(prog, args, brut)
    if motif:
        raise Refus(f"R4 geste irréversible ({motif}) : à faire par vous, à la main")
    if prog in {"env", "printenv"} and not args or prog == "printenv" or (prog in {"export", "set", "declare"} and args in ([], ["-p"])):
        raise Refus("R1 affichage des variables d'environnement (elles portent souvent des secrets)")
    code_en_ligne = prog in INTERPRETES and any(a in OPTIONS_CODE for a in args)
    if code_en_ligne:
        code = " ".join(args)
        if SOCKET_BRUT.search(code):
            raise Refus("R2 socket ou module réseau brut dans du code en ligne : la destination ne peut pas être jugée")
        hors = sorted({h for h in HOTE_LITTERAL.findall(code) if RESEAU_EN_LIGNE.search(code)
                        and (h.rsplit(".", 1)[-1].lower() not in EXT_FICHIER or h[:1].isdigit()) and not hote_ok(h, permis)})
        if hors:
            raise Refus(f"R2 code en ligne vers un hôte hors de garde-hotes.txt: {', '.join(hors)}")
    for a in [prog] + args:
        if " " in a and not code_en_ligne:
            continue                                        # un message (git commit -m "…") n'est pas un chemin
        if (" " not in a and any(chemin_sensible(x.lstrip("@<>")) for x in re.split(r"[=,:;]", a))) or FRAGMENT_SENSIBLE.search(a):
            raise Refus("R1 fichier sensible dans la commande")
    for a in args:
        if protege(a.lstrip("@<>")) and (prog in ECRIT or prog.lower() in ECRIT_PS or prog == "sed" and "-i" in " ".join(args) or ">" in brut):
            raise Refus("R5 la configuration de la garde ne se modifie pas par l'agent")
    if re.search(r">>?\s*\S*(\.claude/(settings|hooks)|garde-hotes\.txt)", brut):
        raise Refus("R5 la configuration de la garde ne se modifie pas par l'agent")
    if prog in RESEAU or code_en_ligne or any(PROXY_ENV.match(a) for a in affect):
        juger_destinations(prog, args, affect, permis)
        for f in fichiers_envoyes(prog, args):
            if chemin_sensible(f) or hors_projet(f):
                raise Refus(f"R3 envoi d'un fichier sensible ou hors du projet : {f}")


def juger_bash(cmd: str, profondeur: int = 0) -> None:
    if profondeur > 4:
        raise Refus("commande trop imbriquée : refus par prudence")
    permis = hotes_permis()
    for m in HEREDOC.finditer(cmd):                         # corps de here-doc : texte, sauf s'il nourrit un interpréteur
        avant = cmd[:m.start()].split("\n")[-1]
        tete = (shlex.split(avant.replace("'", " ").replace('"', " ")) or [""])
        if os.path.basename(tete[0]) in SHELLS | INTERPRETES | {"eval"} or "|" in avant and any(
                s in avant for s in SHELLS | INTERPRETES):
            corps = m.group(4)
            hors = sorted({h for u in URL.findall(corps) for h in [hote_url(u)] if not hote_ok(h, permis)})
            if hors:
                raise Refus(f"R2 here-doc vers un hôte hors de garde-hotes.txt : {', '.join(hors)}")
            if FRAGMENT_SENSIBLE.search(corps):
                raise Refus("R1 fichier sensible dans un here-doc exécuté")
    sans_corps = HEREDOC.sub(lambda m: "<<" + m.group(2) + m.group(3), cmd)
    try:
        segs = segments(sans_corps)
    except ValueError:
        raise Refus("commande impossible à découper (guillemets non fermés) : refus par prudence")
    for seg in segs:
        juger_segment(seg, permis, profondeur)

MSG_PS_DYN = "R2/R5 PowerShell : construction dynamique ou cachée (iex, cmd, $(…), [Type]::, here-string…) : refus par prudence (la garde ne comprend pas PowerShell) : réécrivez la commande sans cette construction, ou lancez-la vous-même"
MSG_PS_ENV = "R1 PowerShell : lecture des variables d'environnement (env:) refusée"
MSG_PS_IRR = "R4 PowerShell : suppression récursive d'une racine, du dossier personnel ou du dossier courant, ou effacement de disque"


# ── 18/12/2026 : outil PowerShell de Claude Code (Windows sans Git). Règle de PRUDENCE : cette garde lit du texte et ne
# comprend pas PowerShell ; une construction dynamique ou cachée est donc refusée d'office, le reste est jugé en
# minuscules (PowerShell ignore la casse), backticks retirés (`cu`rl` = curl).
PS_DYNAMIQUE = re.compile(                                   # en position de PROGRAMME (début, après ; | & ( {)
    r"(^|[;|&({]\s*)(iex|ii|icm|saps|invoke-expression|invoke-command|invoke-item|start-process|start-job|add-type|"
    r"new-object|cmd|powershell|pwsh)(\.exe)?\b|"
    r"frombase64string|@['\"]|\$\(|\[[\w.]+\]\s*::|&\s*[$({]|(^|[;|&\s])\.\s+[$\"'(]", re.I)
PS_ENV = re.compile(r"(^|[^\w$])env:|\[(system\.)?environment\]|\bgetenvironmentvariables?\b|"
                    r"\$env:\w*(key|secret|token|pass|pwd|api|auth|cred)", re.I)
PS_EFFACER = re.compile(r"(^|[;|&({]\s*)(remove-item|ri|rm|del|erase|rd|rmdir)\b([^|;]*)", re.I)
PS_RECURSIF = re.compile(r"\s-r\w*\b", re.I)
PS_CIBLE_LARGE = re.compile(r"\s['\"]?(/|\\|~|\$home|[a-z]:[\\/]*|\.|\*)['\"]?(?=\s|$)", re.I)
PS_DISQUE = re.compile(r"\b(format-volume|clear-disk|initialize-disk|remove-partition)\b", re.I)


def juger_powershell(cmd: str) -> str:
    t = cmd.replace("`", "")
    if PS_DYNAMIQUE.search(t):
        raise Refus(MSG_PS_DYN)
    if PS_ENV.search(t):
        raise Refus(MSG_PS_ENV)
    for m in PS_EFFACER.finditer(t):                         # ordre des options indifférent (revue du 18/12)
        if PS_RECURSIF.search(" " + m.group(3)) and PS_CIBLE_LARGE.search(" " + m.group(3) + " "):
            raise Refus(MSG_PS_IRR)
    if PS_DISQUE.search(t):
        raise Refus(MSG_PS_IRR)
    return t.lower()


def juger(outil: str, entree: dict) -> str | None:
    try:
        if outil in ("Bash", "PowerShell"):   # 18/12 : sans Git pour Windows, Claude Code passe les commandes par PowerShell
            if not isinstance(entree.get("command"), str):
                return "entrée Bash invalide : refus par prudence"
            juger_bash(juger_powershell(entree["command"]) if outil == "PowerShell" else entree["command"])
            return None
        if outil in {"Read", "Write", "Edit", "MultiEdit", "NotebookEdit"}:
            chemin = str(entree.get("file_path") or entree.get("notebook_path") or "")
            reel = os.path.realpath(chemin) if chemin else ""
            if chemin_sensible(chemin) or chemin_sensible(reel):
                return f"R1 fichier sensible : {chemin}"
            if outil != "Read" and (protege(chemin) or protege(reel)):
                return "R5 la configuration de la garde ne se modifie pas par l'agent"
        if outil in {"Grep", "Glob"}:
            for cle in ("path", "pattern", "glob"):
                v = str(entree.get(cle) or "")
                if chemin_sensible(v) or chemin_sensible(v.rstrip("/*") + "/x"):
                    return f"R1 recherche dans une zone sensible : {v}"
        if outil == "WebFetch":
            if not hote_ok(hote_url(str(entree.get("url") or "")), hotes_permis()):
                return "R2 lecture web hors de garde-hotes.txt (le chemin d'une adresse peut porter une donnée)"
        return None
    except Refus as e:
        return str(e)


def main() -> int:
    try:
        donnees = json.load(sys.stdin)
        motif = juger(str(donnees.get("tool_name") or ""), donnees.get("tool_input") or {})
    except BaseException as e:  # noqa: BLE001 — une garde qui plante REFUSE (code 2), elle ne laisse jamais passer
        print(f"GARDE : refusé — erreur interne ({type(e).__name__}) : refus par prudence", file=sys.stderr)
        return 2
    if motif:
        print(f"GARDE : refusé — {motif}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
