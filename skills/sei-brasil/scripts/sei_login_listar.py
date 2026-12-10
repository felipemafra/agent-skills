import json
import urllib.parse
import urllib.request
from playwright.sync_api import sync_playwright


def get_sei_credentials():
    """LÃª usuÃ¡rio e senha do SEI diretamente do daemon local do Bitwarden (localhost:8087)."""
    for query in ["sei", "sei"]:
        url = f"http://localhost:8087/list/object/items?search={urllib.parse.quote(query)}"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        items = data.get("data", {}).get("data", [])
        for it in items:
            if it.get("type") == 1 and it.get("login"):
                login = it["login"]
                if login.get("username") and login.get("password"):
                    return login["username"], login["password"]
    raise RuntimeError("Credencial do SEI nÃ£o encontrada no Bitwarden (localhost:8087).")


def main():
    user, pwd = get_sei_credentials()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(os.environ.get("SEI_URL", "https://sei.orgao.gov.br"), wait_until="domcontentloaded", timeout=30000)

        page.fill("#txtUsuario", user.split("@")[0])
        page.fill("#pwdSenha", pwd)

        org_options = page.eval_on_selector_all(
            "#selOrgao option",
            "opts => opts.map(o => ({value: o.value, text: o.textContent.trim()}))"
        )
        for opt in org_options:
            if "HUSE" in opt["text"].upper() or "UNIRIO" in opt["text"].upper():
                page.select_option("#selOrgao", opt["value"])
                break

        page.click("#sbmAcessar")
        page.wait_for_load_state("networkidle", timeout=30000)

        if "login.php" in page.url:
            err = page.locator(".infraMensagem, #divInfraMensagem").all_inner_texts()
            print("LOGIN_FALHOU:", page.url, err)
            browser.close()
            return

        unidade_atual = page.locator("#lnkInfraUnidade:visible").first.inner_text().strip()
        rows = page.eval_on_selector_all(
            "table.infraTable tbody tr",
            """trs => trs.map(tr => {
                const tds = Array.from(tr.querySelectorAll('td'));
                return tds.map(td => td.innerText.replace(/\\s+/g, ' ').trim());
            })"""
        )
        atrib = [
            " | ".join(r)
            for r in rows
            if r
        ]
        print(f"--- UNIDADE: {unidade_atual} (total={len(rows)}, atribuidos={len(atrib)}) ---")
        for a in atrib:
            print("  ", a)

        browser.close()


if __name__ == "__main__":
    main()
