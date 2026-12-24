// Runs inside the rendered screen and returns {nodes} for design-layout-template.json, or {error}.
// Called by claude_design_layout.py as (config) => Promise; config = {screen, imports: {file: [[name, id]]}}.
async (config) => {
  const sleep = ms => new Promise(done => setTimeout(done, ms));
  const refuse = message => { throw new Error(message); };
  const num = value => Math.round(value * 100) / 100 || 0;
  const px = value => parseFloat(value) || 0;
  const INLINE = new Set(['inline', 'contents']);
  const WEIGHTS = {100: 'Thin', 200: 'Extra Light', 300: 'Light', 400: 'Regular', 500: 'Medium', 600: 'Semi Bold',
                   700: 'Bold', 800: 'Extra Bold', 900: 'Black'};

  // Split on commas outside parentheses.
  function split(text, separator = ',') {
    const parts = ['']; let depth = 0;
    for (const char of text) {
      if (char === '(') depth++;
      if (char === ')') depth--;
      if (char === separator && !depth) parts.push(''); else parts[parts.length - 1] += char;
    }
    return parts.map(part => part.trim()).filter(Boolean);
  }
  function color(text) {
    const rgb = text.match(/^rgba?\(([^)]*)\)$/), srgb = text.match(/^color\(srgb ([^)]*)\)$/);
    if (!rgb && !srgb) refuse(`color ${text} is not supported; use hex or rgb()`);
    const values = (rgb || srgb)[1].split(/[\s,/]+/).filter(Boolean).map(Number);
    const channels = values.slice(0, 3).map(value => Math.round(srgb ? value * 255 : value));
    return {color: '#' + channels.map(value => value.toString(16).padStart(2, '0')).join('').toUpperCase(),
            opacity: num(values.length > 3 ? values[3] : 1)};
  }
  const solid = text => ({type: 'SOLID', ...color(text)});

  function gradient(text) {
    const match = text.match(/^(linear|radial)-gradient\((.*)\)$/s);
    if (!match) refuse(`background ${text.slice(0, 40)} is not supported`);
    const parts = split(match[2]), first = parts[0], paint = {type: `GRADIENT_${match[1].toUpperCase()}`};
    if (!/^(rgba?|color)\(/.test(first)) {
      parts.shift();
      if (match[1] === 'radial') paint.shape = first;
      else if (/deg$/.test(first)) paint.angle = num(parseFloat(first));
      else {
        const sides = {'to top': 0, 'to right': 90, 'to bottom': 180, 'to left': 270};
        if (first in sides) paint.angle = sides[first]; else paint.direction = first;
      }
    } else if (match[1] === 'linear') paint.angle = 180;
    const stops = parts.map(part => {
      const stop = part.match(/^((?:rgba?|color)\([^)]*\))\s*(-?[\d.]+%)?$/);
      if (!stop) refuse(`gradient stop ${part} is not supported; use one percentage per color`);
      return {...color(stop[1]), position: stop[2] ? parseFloat(stop[2]) / 100 : null};
    });
    if (stops[0].position === null) stops[0].position = 0;
    if (stops.at(-1).position === null) stops.at(-1).position = 1;
    for (let i = 1; i < stops.length; i++) {
      if (stops[i].position !== null) continue;
      let next = i; while (stops[next].position === null) next++;
      const start = stops[i - 1].position, step = (stops[next].position - start) / (next - i + 1);
      for (let j = i; j < next; j++) stops[j].position = start + step * (j - i + 1);
    }
    paint.stops = stops.map(stop => ({...stop, position: num(stop.position)}));
    return paint;
  }
  function shadows(text) {
    if (text === 'none') return [];
    return split(text).map(shadow => {
      const parts = split(shadow, ' '), inset = parts.includes('inset');
      const [x, y, blur, spread] = parts.filter(part => /px$/.test(part)).map(px);
      return {type: inset ? 'INNER_SHADOW' : 'DROP_SHADOW', ...color(parts.find(part => /^(rgba?|color)\(/.test(part))),
              x, y, blur, spread};
    });
  }
  function radius(style, box) {
    const corners = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map(corner => {
      const raw = style[`border${corner}Radius`].split(' ');
      const across = raw[0].endsWith('%') ? box.width * px(raw[0]) / 100 : px(raw[0]);
      const last = raw.at(-1), down = last.endsWith('%') ? box.height * px(last) / 100 : px(last);
      if (Math.abs(across - down) > 0.01) refuse('an elliptical corner radius is not supported');
      return num(across);
    });
    return corners.every(corner => corner === corners[0]) ? corners[0] : corners;
  }
  function look(element, style, box) {
    const result = {}, fills = [];
    if (style.backgroundImage !== 'none') {
      for (const layer of split(style.backgroundImage)) fills.unshift(layer.startsWith('url(') ? {type: 'IMAGE'} : gradient(layer));
    }
    const background = solid(style.backgroundColor);
    if (background.opacity) fills.unshift(background);
    if (element.tagName === 'IMG') fills.push({type: 'IMAGE'});
    if (fills.length) result.fills = fills;
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map(side => ({
      weight: style[`border${side}Style`] === 'none' ? 0 : num(px(style[`border${side}Width`])),
      color: style[`border${side}Color`], line: style[`border${side}Style`]}));
    const drawn = sides.filter(side => side.weight && color(side.color).opacity);
    if (drawn.length) {
      if (drawn.some(side => side.color !== drawn[0].color || side.line !== drawn[0].line)) refuse('borders with different colors or styles are not supported');
      result.strokes = [solid(drawn[0].color)];
      const weights = sides.map(side => drawn.includes(side) ? side.weight : 0);
      result.strokeWeight = weights.every(weight => weight === weights[0]) ? weights[0] : weights;
      result.strokeAlign = 'INSIDE';
      if (drawn[0].line !== 'solid') result.strokeStyle = drawn[0].line.toUpperCase();
    }
    const corners = radius(style, box);
    if (Array.isArray(corners) || corners) result.cornerRadius = corners;
    if (+style.opacity !== 1) result.opacity = num(+style.opacity);
    const effects = shadows(style.boxShadow);
    if (effects.length) result.effects = effects;
    return Object.keys(result).length ? result : undefined;
  }
  function check(element, style) {
    const never = {filter: 'none', backdropFilter: 'none', clipPath: 'none', maskImage: 'none', mixBlendMode: 'normal',
                   animationName: 'none', textShadow: 'none', columnCount: 'auto', perspective: 'none'};
    for (const [property, value] of Object.entries(never)) {
      if (style[property] !== value) refuse(`${property} (${style[property]}) is not supported`);
    }
    if (style.outlineStyle !== 'none' && px(style.outlineWidth)) refuse('an outline is not supported; use a border');
    if (style.display === 'list-item' && style.listStyleType !== 'none') refuse('list markers are not supported; write them as text');
    for (const pseudo of ['::before', '::after']) {
      const content = getComputedStyle(element, pseudo).content;
      if (content !== 'none' && content !== 'normal') refuse(`${pseudo} content is not supported; use an element`);
    }
  }
  function font(style) {
    const weight = +style.fontWeight, italic = style.fontStyle !== 'normal';
    const name = WEIGHTS[weight] || String(weight);
    const result = {fontFamily: split(style.fontFamily)[0].replace(/^["']|["']$/g, ''),
                    fontStyle: italic ? (weight === 400 ? 'Italic' : `${name} Italic`) : name, fontWeight: weight,
                    fontSize: num(px(style.fontSize)),
                    lineHeight: style.lineHeight === 'normal' ? 'auto' : num(px(style.lineHeight)), color: [solid(style.color)]};
    if (px(style.letterSpacing)) result.letterSpacing = num(px(style.letterSpacing));
    const cases = {uppercase: 'UPPER', lowercase: 'LOWER', capitalize: 'TITLE'};
    if (cases[style.textTransform]) result.textCase = cases[style.textTransform];
    return result;
  }
  // An underline is drawn through inline children, but they do not inherit the property.
  function decoration(element, stop) {
    const lines = new Set();
    for (let node = element; node; node = node === stop ? null : node.parentElement) {
      for (const line of getComputedStyle(node).textDecorationLine.split(' ')) lines.add(line);
    }
    const names = [['underline', 'UNDERLINE'], ['line-through', 'STRIKETHROUGH'], ['overline', 'OVERLINE']];
    return names.filter(([line]) => lines.has(line)).map(([, name]) => name).join(' ') || undefined;
  }
  // Text of one or more inline nodes, joined once, with a run for each change of style.
  function text(nodes, owner) {
    const whiteSpace = getComputedStyle(owner).whiteSpace, keep = /^(pre$|pre-wrap|break-spaces)/.test(whiteSpace), runs = [];
    const BREAK = '\uE000';  // a <br>, kept apart from line breaks in the source, which only count as spaces
    const add = (characters, element) => {
      const style = {...font(getComputedStyle(element)), decoration: decoration(element, owner)};
      const id = element === owner ? undefined : element.dataset.node;
      const last = runs.at(-1);
      if (last && last.key === JSON.stringify([style, id])) last.characters += characters;
      else runs.push({key: JSON.stringify([style, id]), characters, style, id});
    };
    (function visit(list) {
      for (const node of list) {
        if (node.nodeType === Node.TEXT_NODE) add(node.data, node.parentElement);
        else if (node.localName === 'br') add(BREAK, node.parentElement);
        else if (node.nodeType === Node.ELEMENT_NODE) visit(node.childNodes);
      }
    })(nodes);
    if (!keep) {
      let space = true;
      for (const run of runs) {
        run.characters = [...run.characters.replace(whiteSpace === 'pre-line' ? /[ \t\r\f]+/g : /\s+/g, ' ')].filter(char => {
          const skip = char === ' ' && space; space = char === ' ' || char === '\n' || char === BREAK; return !skip;
        }).join('');
      }
      if (runs.length) runs.at(-1).characters = runs.at(-1).characters.trimEnd();
    }
    for (const run of runs) run.characters = run.characters.replaceAll(BREAK, '\n');
    const visible = runs.filter(run => run.characters), main = visible.find(run => run.characters.trim()) || visible[0];
    const {decoration: line, ...rest} = main.style, result = {characters: visible.map(run => run.characters).join(''), ...rest};
    if (line) result.decoration = line;
    const align = {center: 'CENTER', right: 'RIGHT', end: 'RIGHT', justify: 'JUSTIFIED'}[getComputedStyle(owner).textAlign];
    if (align) result.align = align;
    if (visible.length > 1) {
      result.runs = visible.map(run => ({...(run.id ? {id: run.id} : {}), characters: run.characters, ...run.style}));
    }
    return result;
  }
  // The line boxes a piece of text takes up; a range alone reports only the height of the letters.
  function textBox(nodes, lineHeight) {
    const range = document.createRange();
    range.setStartBefore(nodes[0]); range.setEndAfter(nodes.at(-1));
    const box = range.getBoundingClientRect();
    if (lineHeight === 'auto') return box;
    const lines = Math.max(1, Math.round((box.height - lineHeight) / lineHeight) + 1), height = lines * lineHeight;
    // Chromium rounds the space above the letters down to a whole pixel.
    return {x: box.x, y: box.y - Math.floor((height - box.height) / 2), width: box.width, height};
  }

  // --- Wait until the page has stopped changing and its fonts have loaded.
  try {
    let root, last = '', same = 0;
    for (let i = 0; i < 200 && same < 5; i++) {
      await sleep(50);
      root = [...document.body.querySelectorAll('[data-dc-tpl]')].find(e => e.getBoundingClientRect().height > 0);
      const now = root && !document.documentElement.classList.contains('sc-dc-streaming') ? root.outerHTML : '';
      same = now && now === last ? same + 1 : 0; last = now;
    }
    if (same < 5) refuse('the screen did not finish drawing');
    const broken = document.querySelector('.sc-placeholder,.sc-placeholder-error,.sc-missing,.sc-unresolved');
    if (broken) refuse(`part of the screen did not draw: ${broken.textContent.trim().slice(0, 80) || broken.className}`);
    await document.fonts.ready;
    for (let i = 0; i < 500 && [...document.fonts].some(face => face.status === 'loading'); i++) await sleep(20);
    const failed = [...document.fonts].filter(face => face.status === 'error' || face.status === 'loading');
    if (failed.length) refuse('missing font: ' + failed.map(f => `${f.family.replace(/"/g, '')} ${f.weight} ${f.style}`).join(', ')
                              + '; store it with claude_design_freeze.py --font');
    await Promise.all([...document.images].map(image => image.decode().catch(() => refuse(`image did not load: ${image.getAttribute('src')}`))));

    // --- Imported components lose their data-node when drawn: take it back from the source order.
    const hosts = new Map();
    const component = element => element.dataset.scName;
    function name(owner, file) {
      const found = [];
      (function visit(element) {
        for (const child of element.children) component(child) ? found.push(child) : visit(child);
      })(owner);
      const wanted = config.imports[file] || [], counts = {};
      const exact = found.length === wanted.length && found.every((host, i) => component(host) === wanted[i][0]);
      found.forEach((host, i) => {
        const kind = component(host); counts[kind] = (counts[kind] || 0) + 1;
        hosts.set(host, (exact && wanted[i][1]) || `${kind}[${counts[kind]}]`);
        name(host, `${kind}.dc.html`);
      });
    }
    name(root.closest('#dc-root') || root.parentElement, `${config.screen}.dc.html`);

    // --- Measure.
    const origin = root.getBoundingClientRect(), nodes = [], ids = new Set(), probes = [];
    function unique(id) {
      let result = id, copy = 1;
      while (ids.has(result)) result = `${id}#${++copy}`;
      ids.add(result); return result;
    }
    function record(id, path, type, box, extra) {
      const node = {id, path, name: path.split('/').pop(), type, x: num(box.x - origin.x), y: num(box.y - origin.y),
                    width: num(box.width), height: num(box.height)};
      for (const [key, value] of Object.entries(extra)) if (value !== undefined) node[key] = value;
      nodes.push(node);
    }
    function layout(style) {
      const padding = ['Top', 'Right', 'Bottom', 'Left'].map(side => num(px(style[`padding${side}`])));
      if (/flex$/.test(style.display)) {
        const column = style.flexDirection.startsWith('column');
        return {mode: column ? 'VERTICAL' : 'HORIZONTAL', gap: num(px(column ? style.rowGap : style.columnGap)), padding};
      }
      if (/grid$/.test(style.display)) return {mode: 'GRID', gap: num(px(style.columnGap)), rowGap: num(px(style.rowGap)), padding};
    }
    const blank = node => node.nodeType === Node.TEXT_NODE ? !node.data.trim() : node.nodeType !== Node.ELEMENT_NODE;
    const flows = element => [...element.children].every(child => child.localName === 'br' ||
      (INLINE.has(getComputedStyle(child).display) && !['svg', 'img', 'input', 'textarea'].includes(child.localName) && flows(child)));

    // scope: the component copy the element is in; parent: nearest identified ancestor.
    function walk(element, scope, parent, path, step) {
      const style = getComputedStyle(element);
      if (style.display === 'none' || style.visibility === 'hidden') return;
      const tag = element.localName, own = element.dataset.node;
      if (own !== undefined && !/^[\w.-]+$/.test(own)) refuse(`data-node "${own}" may only use letters, digits, ".", "_" and "-"`);
      if (hosts.has(element)) scope = [scope, hosts.get(element)].filter(Boolean).join('/');
      const id = unique(element === root ? config.screen : hosts.has(element) ? scope
        : own ? [scope, own].filter(Boolean).join('/') : `${parent}/${step}`);
      if (hosts.has(element)) scope = id;
      const here = element === root ? config.screen : `${path}/${hosts.has(element) ? id.split('/').pop() : own || step}`;
      try { check(element, style); } catch (error) { refuse(`${here}: ${error.message}`); }
      const box = element.getBoundingClientRect();
      const extra = {};
      try { extra.style = look(element, style, box); } catch (error) { refuse(`${here}: ${error.message}`); }
      const turn = style.transform.match(/^matrix\(([^)]*)\)$/);
      if (style.transform !== 'none') {
        if (!turn) refuse(`${here}: 3D transforms are not supported`);
        const [a, b] = turn[1].split(',').map(Number), angle = num(Math.atan2(b, a) * 180 / Math.PI);
        if (angle) extra.rotation = angle;
      }
      if (tag === 'svg') return record(id, here, 'VECTOR', box, extra);
      if (tag === 'img') return record(id, here, 'RECTANGLE', box, extra);

      const content = [...element.childNodes].filter(node => !blank(node));
      if (tag === 'input' || tag === 'textarea') {
        record(id, here, 'FRAME', box, extra);
        const value = element.value || element.placeholder;
        if (!value) return;
        if (['checkbox', 'radio', 'range', 'color', 'file', 'date'].includes(element.type)) refuse(`${here}: <input type=${element.type}> is not supported; draw it`);
        const shown = element.value ? style : getComputedStyle(element, '::placeholder'), written = font(shown);
        const height = written.lineHeight === 'auto' || tag === 'textarea' ? element.clientHeight - px(style.paddingTop) - px(style.paddingBottom) : written.lineHeight;
        const inner = {x: box.x + px(style.borderLeftWidth) + px(style.paddingLeft), width: element.clientWidth - px(style.paddingLeft) - px(style.paddingRight), height};
        inner.y = tag === 'textarea' ? box.y + px(style.borderTopWidth) + px(style.paddingTop) : box.y + (box.height - height) / 2;
        if (![...document.fonts].some(f => f.status === 'loaded' && f.family.replace(/"/g, '') === written.fontFamily)) refuse(`${here}: font ${written.fontFamily} is not stored`);
        return record(unique(`${id}/text`), `${here}/text`, 'TEXT', inner, {text: {characters: value, ...written}});
      }
      const hasText = element.textContent.trim() !== '';
      if (hasText && flows(element) && !hosts.has(element)) {
        [element, ...element.querySelectorAll('*')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()))
          .forEach(e => probes.push(e));
        const words = text(element.childNodes, element);
        const plain = !extra.style || Object.keys(extra.style).every(key => key === 'opacity');
        const padded = ['Top', 'Right', 'Bottom', 'Left'].some(side => px(style[`padding${side}`]));
        if (plain && !padded && !/flex$|grid$/.test(style.display) && tag !== 'button') {
          const area = INLINE.has(style.display) ? textBox([...element.childNodes], words.lineHeight) : box;
          return record(id, here, 'TEXT', area, {...extra, text: words});
        }
        record(id, here, 'FRAME', box, {layout: layout(style), ...extra});
        return record(unique(`${id}/text`), `${here}/text`, 'TEXT', textBox(content, words.lineHeight), {text: words});
      }
      record(id, here, 'FRAME', box, {layout: layout(style), ...extra});
      const counts = {};
      for (const child of element.childNodes) {
        if (blank(child)) continue;
        if (hosts.has(child)) { walk(child, scope, id, here, ''); continue; }
        const kind = child.nodeType === Node.TEXT_NODE ? 'text' : child.localName;
        if (kind === 'br') continue;
        const index = counts[kind] = (counts[kind] || 0) + 1, name = `${kind}[${index}]`;
        if (kind === 'text') {
          probes.push(element);
          const words = text([child], element);
          record(unique(`${id}/${name}`), `${here}/${name}`, 'TEXT', textBox([child], words.lineHeight), {text: words});
        } else walk(child, scope, id, here, name);
      }
    }
    walk(root, '', '', '', '');
    probes.forEach(element => element.setAttribute('data-font-probe', ''));
    return {nodes};
  } catch (error) {
    return {error: error.message};
  }
}
