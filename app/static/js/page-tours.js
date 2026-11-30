/* Shared page tours. No external library, network calls, or form submissions. */
(() => {
  'use strict';
  const script = document.querySelector('script[data-jbs-page-tour]');
  if (!script || document.querySelector('.jbs-tour-launch')) return;
  const role = script.dataset.role.toLowerCase().replace(/_/g, ' ');
  const roleHelp = {
    student: 'Follow your project stage, complete required information, upload documents and respond to feedback. Your next action depends on your current stage.',
    scholar: 'Review the students and projects assigned to you. Open a record to see its documents, supervision tasks and outstanding decisions.',
    supervisor: 'Review assigned submissions and provide supervision feedback. Check the latest documents before recording your decision.',
    examiner: 'Open your assigned assessments, review the submitted work and complete the required assessment and outcome.',
    reviewer: 'Review assigned ethics applications, examine supporting documents and record your feedback and recommendation.',
    dean: 'Review the committee information and submissions available to your account. Open a record to inspect its status and supporting documents.',
    rec: 'Review ethics submissions and committee outcomes. Open an application to inspect its documents and review history.',
    hdc: 'Review the approvals awaiting HDC action. Check the supporting records before approving or returning an item.',
    admin: 'Manage users, submissions, assignments and workflow queues. Select a record to review its details before updating it.',
    'main admin': 'Manage users, access and workflow settings, and review the queues that need administrative action.',
    'super admin': 'Manage users, access and workflow settings, and review submissions and administrative queues.',
    maintenance: 'Review operational tools and system status. Check the scope of each action before changing system settings.'
  };
  const explanations = [
    [/login activity|last.*login/i, 'See who has never signed in and when other users last signed in. Weekly reminders require working email settings and the scheduled service.'],
    [/survey builder|edit survey|create survey/i, 'Build the questionnaire with sections, questions and answer types. Configure choices and required answers, then save and review the survey before inviting participants.'],
    [/answer type|question/i, 'Choose the format that fits the question. Choice questions need answer options; grids need rows and columns. Required questions must be completed by respondents.'],
    [/tier|section/i, 'Organise related questions or information into clear groups. Check the order and labels so users can follow the form.'],
    [/survey|response/i, 'Open an available survey to answer its questions, or review responses if your role permits it. Check required fields before submitting.'],
    [/profile|personal|contact/i, 'Keep your information accurate. Complete the required profile fields to unlock any workspace actions that depend on them.'],
    [/popia|privacy|consent/i, 'Read how personal information is used and record your consent where required before continuing.'],
    [/additional assessment/i, 'Track cases needing another assessment. The available assignment, nomination and result actions depend on the case stage and your permissions.'],
    [/correction|revision|feedback/i, 'Review the requested changes and supporting feedback. Provide revised documents or your response before sending the work for review.'],
    [/hdc|approval|decision|outcome/i, 'Review the supporting information and current stage before recording a decision. A decision may move the record to the next workflow stage.'],
    [/jbs\s*5|proposal/i, 'Capture and review the project proposal and required supporting information. Check all required fields before submitting it for approval.'],
    [/jbs\s*10|nomination/i, 'Review the nomination details and supporting records. Complete the fields available at this workflow stage before submitting.'],
    [/ethics|form [abcd]|submission folder/i, 'Review the ethics application or submission group and its supporting documents. Open a record to see the information and actions available to your role.'],
    [/document|upload|attachment/i, 'Upload or download the supporting files for this record. Follow the file type and size instructions and check that the latest version is attached.'],
    [/booking|panel|calendar|schedule/i, 'Review available dates and existing bookings. Check the project and participants before confirming a booking or changing a schedule.'],
    [/user|access|permission|role/i, 'Review the account and its access carefully. Changes to roles determine which workspaces and actions that person can use.'],
    [/student/i, 'Review the students visible to your role. Open a student or project to see the details and outstanding work available to you.'],
    [/supervisor|assessor|examiner|reviewer|matching/i, 'Review the available or assigned people and their details. Where assignment controls are available, check suitability and workload before selecting someone.'],
    [/project|capstone/i, 'Open a project to see its status, documents and next steps. Create or edit a project only where your current role and stage allow it.'],
    [/reminder|notification/i, 'Review outstanding work and reminders. Email delivery depends on the mail service; check the on-screen status for any delivery problem.'],
    [/discipline/i, 'Review the academic disciplines used to organise projects and support matching. Use the available controls to manage the list.'],
    [/report|analytics|overview|dashboard|statistics/i, 'Use the totals and status summaries to find work that needs attention. Open the relevant queue or record for the full details.'],
    [/password|security/i, 'Use these controls to manage account security. Check the account and instructions before saving or requesting a reset.'],
    [/filter|search/i, 'Narrow the records using the available fields. Apply the filter to refresh the results and clear it to see the full list again.'],
    [/export|download/i, 'Download the records available to your role. Check any filters first, and handle exported personal information carefully.']
  ];
  const pageTabs = new URLSearchParams(location.search);
  const scope = ['panel','tab','approval_set'].map(key => pageTabs.get(key) || '').join(':');
  const storageKey = 'jbs-tour:v1:' + script.dataset.account + ':' + script.dataset.workspace + ':' + role + ':' + location.pathname + ':' + scope;
  let seen = false;
  try { seen = localStorage.getItem(storageKey) === 'done'; } catch (_) { /* Storage is optional. */ }
  const launch = document.createElement('button');
  launch.type = 'button'; launch.className = 'jbs-tour-launch';
  launch.textContent = seen ? '? Page tour' : '? New here? Page tour';
  launch.setAttribute('aria-label', 'Start guided tour of this page');
  document.body.append(launch);
  const dialog = document.createElement('dialog');
  dialog.className = 'jbs-tour-dialog';
  dialog.setAttribute('aria-labelledby', 'jbs-tour-title');
  dialog.setAttribute('aria-describedby', 'jbs-tour-text');
  dialog.innerHTML = '<div class="jbs-tour-spot" aria-hidden="true"></div><section class="jbs-tour-panel"><div class="jbs-tour-progress" aria-live="polite"></div><h2 id="jbs-tour-title"></h2><p id="jbs-tour-text"></p><div class="jbs-tour-controls"><button type="button" data-action="close">Skip tour</button><button type="button" data-action="back">Back</button><button type="button" data-action="next">Next</button></div></section>';
  document.body.append(dialog);
  const panel = dialog.querySelector('.jbs-tour-panel');
  const spot = dialog.querySelector('.jbs-tour-spot');
  const back = dialog.querySelector('[data-action="back"]');
  const next = dialog.querySelector('[data-action="next"]');
  let steps = [], index = 0, scrollBefore = 0;
  const visible = element => element.getClientRects().length && getComputedStyle(element).visibility !== 'hidden' && !element.closest('[inert], [aria-hidden="true"], dialog, aside, nav, .sidebar, .ethics-sidebar, .jbs-tour-dialog');
  function describe(title) {
    const found = explanations.find(([pattern]) => pattern.test(title));
    return found ? found[1] : 'This section covers “' + title + '”. Read its instructions and review the information shown here. The controls available depend on your role and the record’s current stage.';
  }
  function collectSteps() {
    const main = document.querySelector('main, #main-content, .main-content, .admin-main, .content-wrapper, .content') || document.body;
    const heading = [...main.querySelectorAll('h1,h2')].find(visible);
    const result = [{element: heading || main, title: heading?.textContent.trim() || document.title, text: 'You are viewing the ' + script.dataset.workspace.toUpperCase() + ' workspace as ' + role + '. ' + (roleHelp[role] || 'Review the information and tasks available to your role. Open a record to see its details and permitted actions.')}];
    const navigation = document.querySelector('.ethics-sidebar__nav, aside nav, .sidebar, aside');
    const navBounds = navigation?.getBoundingClientRect();
    if (navigation && navigation.getClientRects().length && navBounds.right > 0 && navBounds.left < innerWidth && getComputedStyle(navigation).visibility !== 'hidden') result.push({element:navigation, title:'Find your way around', text:'Use the navigation to move between the pages available to your account. The highlighted item shows your current location. You can replay Page tour on any page.'});
    for (const element of main.querySelectorAll('h1,h2,h3,h4,h5,h6,summary,[data-tour-title]')) {
      if (!visible(element)) continue;
      const title = (element.dataset.tourTitle || element.textContent).trim().replace(/\s+/g,' ');
      if (!title) continue;
      result.push({element, title, text:element.dataset.tourDescription || describe(title)});
    }
    const form = [...main.querySelectorAll('form')].find(visible);
    if (form) result.push({element:form.querySelector('input:not([type="hidden"]), select, textarea, button') || form, title:'Complete and save your work', text:'Required fields must be completed. Review your entries and any file requirements, then use the form’s Save, Submit or Apply button. This tour does not change or submit anything.'});
    const table = [...main.querySelectorAll('table')].find(visible);
    if (table) result.push({element:table.querySelector('thead') || table, title:'Work with the records', text:'Read the column headings, then use the action beside the relevant record to view or update it. If filters or page controls are shown, use them to find other records.'});
    return result;
  }
  function position() {
    if (!dialog.open) return;
    const rect = steps[index].element.getBoundingClientRect();
    const x = Math.max(4, rect.left - 5), y = Math.max(4, rect.top - 5);
    Object.assign(spot.style,{left:x+'px',top:y+'px',width:Math.max(12,Math.min(rect.right+5,innerWidth-4)-x)+'px',height:Math.max(12,Math.min(rect.bottom+5,innerHeight-4)-y)+'px'});
    panel.style.top = ''; panel.style.bottom = '24px';
    const card = panel.getBoundingClientRect();
    if (rect.bottom > card.top && rect.top < card.bottom && rect.right > card.left) { panel.style.bottom = ''; panel.style.top = '20px'; }
  }
  function show() {
    const step = steps[index];
    step.element.scrollIntoView({block:'center',behavior:'instant'});
    dialog.querySelector('h2').textContent = step.title;
    dialog.querySelector('p').textContent = step.text;
    dialog.querySelector('.jbs-tour-progress').textContent = 'Step ' + (index+1) + ' of ' + steps.length;
    back.disabled = index === 0; next.textContent = index === steps.length-1 ? 'Finish' : 'Next';
    position();
  }
  function finish(completed) {
    if (completed) { try { localStorage.setItem(storageKey,'done'); } catch (_) {} launch.textContent = '? Page tour'; }
    dialog.close(); window.scrollTo({top:scrollBefore,behavior:'instant'}); launch.focus({preventScroll:true});
  }
  launch.addEventListener('click', () => { steps = collectSteps(); index = 0; scrollBefore = scrollY; dialog.showModal(); show(); next.focus(); });
  dialog.addEventListener('click', event => { const action = event.target.dataset.action; if(action==='close') finish(false); if(action==='back' && index>0) {index--;show();} if(action==='next') {if(index===steps.length-1) finish(true); else {index++;show();}} });
  dialog.addEventListener('cancel', event => {event.preventDefault();finish(false);});
  window.addEventListener('resize',position); window.addEventListener('scroll',position,true);
})();
