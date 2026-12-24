// Test stand-in for Claude Design's support.js, which is not stored here. It draws only what the adapter tests need:
// markup, {{holes}} from renderVals(), and <dc-import>, with the same marker attributes as the real one.
// Run the tests against the real script with HLS_CLAUDE_DESIGN_RUNTIME=<path to dc-runtime.js>.
addEventListener('DOMContentLoaded', async () => {
  window.DCLogic = class { constructor(props) { this.props = props; } renderVals() { return {}; } };
  const number = {next: 0};
  async function draw(doc, props) {
    const code = doc.querySelector('script[data-dc-script]').textContent;
    const values = new (new Function('DCLogic', code + ';return Component')(window.DCLogic))(props).renderVals();
    const template = doc.querySelector('x-dc');
    for (const head of template.querySelectorAll('helmet > *')) document.head.append(document.importNode(head, true));
    template.querySelector('helmet')?.remove();
    const content = document.importNode(template, true);
    const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT);
    for (let text; (text = walker.nextNode());) text.data = text.data.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, key) => values[key] ?? '');
    for (const element of content.querySelectorAll('*')) element.setAttribute('data-dc-tpl', number.next++);
    for (const item of content.querySelectorAll('dc-import')) {
      const name = item.getAttribute('name'), host = document.createElement('div');
      const given = Object.fromEntries([...item.attributes].map(a => [a.name, a.value]));
      const source = await (await fetch(`./${name}.dc.html`)).text();
      host.dataset.scName = name; host.dataset.dcTpl = item.dataset.dcTpl;
      host.append(...await draw(new DOMParser().parseFromString(source, 'text/html'), given));
      item.replaceWith(host);
    }
    return [...content.childNodes];
  }
  const root = document.createElement('div'), page = document.querySelector('x-dc');
  root.id = 'dc-root';
  const nodes = await draw(document, {});
  page.replaceWith(root); root.append(...nodes);
});
