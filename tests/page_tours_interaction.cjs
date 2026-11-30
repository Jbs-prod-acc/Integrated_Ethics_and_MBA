/* Dependency-free interaction checks; layout still requires a real browser. */
const { strict: assert } = require('node:assert');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

class Element {
  constructor(text = '') {
    this.textContent = text;
    this.dataset = {};
    this.style = {};
    this.events = {};
    this.hidden = false;
  }
  addEventListener(name, callback) { this.events[name] = callback; }
  setAttribute() {}
  getClientRects() { return this.hidden ? [] : [this.getBoundingClientRect()]; }
  getBoundingClientRect() { return { left: 40, top: 80, right: 480, bottom: 130 }; }
  closest() { return null; }
  scrollIntoView() { this.scrolled = true; }
  focus() { this.focused = true; }
  showModal() { this.open = true; }
  close() { this.open = false; }
}

function run(role, workspace, blockedStorage = false) {
  const body = new Element();
  const appended = [];
  body.append = element => appended.push(element);
  const title = new Element('Student Dashboard');
  const projects = new Element('My projects');
  const hidden = new Element('Restricted section');
  hidden.hidden = true;
  const main = new Element();
  let headings = [title, projects, hidden];
  main.querySelectorAll = selector => selector === 'h1,h2' ? [title] : selector.includes('h3') ? headings : [];
  const controls = {};
  let launch, dialog;
  const script = { dataset: { account:'account-a', role, workspace } };
  const document = {
    body,
    title:'JBS',
    querySelector(selector) {
      if (selector.includes('script[')) return script;
      if (selector.startsWith('main,')) return main;
      return null;
    },
    createElement(type) {
      const element = new Element();
      if (type === 'button') launch = element;
      if (type === 'dialog') {
        dialog = element;
        for (const selector of ['.jbs-tour-panel','.jbs-tour-spot','h2','p','.jbs-tour-progress','[data-action="back"]','[data-action="next"]']) controls[selector] = new Element();
        element.querySelector = selector => controls[selector];
      }
      return element;
    }
  };
  const stored = new Map();
  const context = {
    document, location: { pathname:'/dashboard',search:'?panel=students' },
    URLSearchParams, innerWidth:1200,innerHeight:800,scrollY:200,
    getComputedStyle: () => ({visibility:'visible'}),
    localStorage: {
      getItem(key) { if (blockedStorage) throw Error('disabled'); return stored.get(key); },
      setItem(key,value) { if (blockedStorage) throw Error('disabled'); stored.set(key,value); }
    },
    window: { addEventListener() {},scrollTo(value) { context.restored = value.top; } }
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../app/static/js/page-tours.js'),'utf8'),context);
  assert.equal(appended.length,2);
  launch.events.click();
  assert.equal(dialog.open,true);
  assert.ok(controls.p.textContent.includes(workspace.toUpperCase()));
  assert.equal(controls['[data-action="back"]'].disabled,true);
  const click = action => dialog.events.click({target:{dataset:{action}}});
  click('next');
  assert.equal(controls.h2.textContent,'Student Dashboard');
  click('next');
  assert.equal(controls.h2.textContent,'My projects');
  assert.ok(controls.p.textContent.includes('project'));
  assert.equal(controls['[data-action="next"]'].textContent,'Finish');
  click('back');
  assert.equal(controls.h2.textContent,'Student Dashboard');
  click('next'); click('next');
  assert.equal(dialog.open,false);
  assert.equal(context.restored,200);
  assert.equal(launch.focused,true);
  if (!blockedStorage) assert.ok([...stored.keys()][0].includes('account-a:' + workspace + ':' + role + ':/dashboard:students'));
  headings.push(new Element('Documents'));
  launch.events.click();
  assert.equal(controls['.jbs-tour-progress'].textContent,'Step 1 of 4');
  let prevented = false;
  dialog.events.cancel({preventDefault(){prevented=true;}});
  assert.equal(prevented,true);
  assert.equal(dialog.open,false);
}

run('student','mba');
run('reviewer','ethics');
run('admin','mba',true);
console.log('Passed 3 tour interaction scenarios: navigation, hidden sections, dynamic headings, completion, Escape and unavailable storage.');
