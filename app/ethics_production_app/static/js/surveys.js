(() => {
  'use strict';
  document.querySelectorAll('[data-survey-slider]').forEach(slider => {
    slider.addEventListener('input', () => { slider.nextElementSibling.value = slider.value; });
  });
  document.querySelectorAll('form[method="post"]').forEach(postForm => {
    postForm.addEventListener('submit', event => {
      if (document.querySelector('.survey-workspace')) return;
      if (!postForm.checkValidity()) return;
      if (postForm.dataset.submitting === 'true') {
        event.preventDefault();
        return;
      }
      postForm.dataset.submitting = 'true';
      postForm.setAttribute('aria-busy', 'true');
      const button = event.submitter;
      if (button) {
        button.setAttribute('aria-disabled', 'true');
        setTimeout(() => { button.disabled = true; }, 0);
      }
    });
  });
  window.addEventListener('pageshow', () => {
    document.querySelectorAll('form[data-submitting="true"]').forEach(postForm => {
      delete postForm.dataset.submitting;
      postForm.removeAttribute('aria-busy');
      postForm.querySelectorAll('button[aria-disabled="true"]').forEach(button => {
        button.disabled = false;
        button.removeAttribute('aria-disabled');
      });
    });
  });
  const form = document.querySelector('#survey-builder-form');
  if (!form) return;
  const questions = document.querySelector('#questions');
  const template = document.querySelector('#survey-question-template');
  let nextId = 0;
  function updateQuestions() {
    const rows = [...questions.children];
    document.querySelector('#add-question').disabled = rows.length >= 100;
    document.querySelector('#add-section').disabled = rows.length >= 100;
    rows.forEach((row, index) => {
      row.querySelector('.survey-question-number').textContent = `Question ${index + 1}`;
      row.querySelector('input[type="checkbox"]').value = String(index);
      const remove = row.querySelector('.survey-remove-button');
      remove.disabled = rows.length === 1;
      remove.setAttribute('aria-label', `Remove question ${index + 1}`);
      remove.title = rows.length === 1 ? 'A survey needs at least one question.' : '';
    });
    document.querySelector('#question-count').textContent = `${rows.length} question${rows.length === 1 ? '' : 's'} added`;
  }
  function addQuestion(value = {}, focus = false) {
    if (questions.children.length >= 100) return;
    const row = template.content.firstElementChild.cloneNode(true);
    const uid = nextId++;
    const text = row.querySelector('.survey-question-text');
    const type = row.querySelector('.survey-question-type');
    const required = row.querySelector('input[type="checkbox"]');
    text.id = `question-text-${uid}`;
    row.querySelector('.survey-question-text-label').htmlFor = text.id;
    type.id = `question-type-${uid}`;
    row.querySelector('.survey-question-type-label').htmlFor = type.id;
    required.id = `question-required-${uid}`;
    row.querySelector('.survey-checkbox label').htmlFor = required.id;
    text.value = value.text || '';
    type.value = [...type.options].some(option => option.value === value.type) ? value.type : 'text';
    row.querySelector('.survey-section').value = value.section || '';
    row.querySelector('.survey-subsection').value = value.subsection || '';
    row.querySelector('.survey-options').value = (value.options || []).join('\n');
    row.querySelector('.survey-rows').value = (value.rows || []).join('\n');
    function typeChanged() {
      const choice = ['radio', 'checkbox', 'select', 'ranking', 'matrix', 'matrix_multi'].includes(type.value);
      row.querySelector('.survey-options-wrap').hidden = !choice;
      row.querySelector('.survey-options').required = choice;
      const grid = ['matrix', 'matrix_multi'].includes(type.value);
      row.querySelector('.survey-rows-wrap').hidden = !grid;
      row.querySelector('.survey-rows').required = grid;
      const hints = {ranking: 'Students rank every choice once, without duplicates.', matrix: 'One answer per grid row.', matrix_multi: 'Students can select several answers in each row.', slider: 'Students select a whole number from 0 to 100.', consent: 'Use the question text for your acknowledgement statement.'};
      row.querySelector('.survey-answer-help').textContent = hints[type.value] || '';
    }
    type.addEventListener('change', typeChanged);
    typeChanged();
    required.checked = Boolean(value.required);
    row.querySelector('.survey-remove-button').addEventListener('click', () => {
      const focusRow = row.previousElementSibling || row.nextElementSibling;
      row.remove();
      updateQuestions();
      focusRow?.querySelector('.survey-question-text').focus();
    });
    questions.appendChild(row);
    updateQuestions();
    if (focus) text.focus();
  }
  document.querySelector('#add-question').addEventListener('click', () => {
    const last = questions.lastElementChild;
    addQuestion({section: last?.querySelector('.survey-section').value || '', subsection: last?.querySelector('.survey-subsection').value || ''}, true);
  });
  document.querySelector('#add-section').addEventListener('click', () => {
    addQuestion({section: `Section ${new Set([...questions.children].map(row => row.querySelector('.survey-section').value).filter(Boolean)).size + 1}`}, true);
    questions.lastElementChild.querySelector('.survey-section').focus();
  });
  const initial = JSON.parse(document.querySelector('#survey-initial-questions').textContent || '[]');
  (initial.length ? initial : [{}]).forEach(value => addQuestion(value));
  const audience = document.querySelector('#audience');
  function audienceChanged() {
    const delayed = audience.value === 'delayed_applications';
    const selected = audience.value === 'selected_students';
    document.querySelector('#delay-wrap').hidden = !delayed;
    document.querySelector('#delay-days').disabled = !delayed;
    document.querySelector('#delay-days').required = delayed;
    document.querySelector('#student-wrap').hidden = !selected;
    document.querySelector('#survey-students').disabled = !selected;
    document.querySelector('#survey-students').required = selected;
  }
  audience.addEventListener('change', audienceChanged);
  audienceChanged();
  // Positional indexes must match the posted arrays after any row is removed.
  form.addEventListener('submit', () => updateQuestions());
  const dialog = document.querySelector('#survey-preview');
  document.querySelector('#preview-survey').addEventListener('click', () => {
    const content = document.querySelector('#preview-content');
    content.replaceChildren();
    const title = document.createElement('h3');
    title.textContent = document.querySelector('#survey-title').value.trim() || 'Untitled survey';
    content.appendChild(title);
    const intro = document.querySelector('#survey-introduction').value.trim();
    if (intro) {
      const paragraph = document.createElement('p');
      paragraph.className = 'survey-introduction';
      paragraph.textContent = intro;
      content.appendChild(paragraph);
    }
    [...questions.children].forEach((row, index) => {
      const field = document.createElement('div');
      field.className = 'survey-field';
      const label = document.createElement('label');
      const isRequired = row.querySelector('input[type="checkbox"]').checked;
      label.textContent = `${index + 1}. ${row.querySelector('.survey-question-text').value.trim() || 'Your question'}${isRequired ? ' *' : ''}`;
      const type = row.querySelector('.survey-question-type').value;
      const section = row.querySelector('.survey-section').value.trim();
      const subsection = row.querySelector('.survey-subsection').value.trim();
      if (section || subsection) {
        const group = document.createElement('p');
        group.className = 'survey-help';
        group.textContent = [section, subsection].filter(Boolean).join(' / ');
        field.appendChild(group);
      }
      const choiceTypes = ['radio', 'checkbox', 'select'];
      const scales = {rating: 1, likert: 1, likert7: 1, rating10: 1, nps: 0};
      const isSelect = type in scales || type === 'yes_no' || choiceTypes.includes(type);
      if (['radio', 'checkbox'].includes(type)) {
        field.appendChild(label);
        row.querySelector('.survey-options').value.split('\n').map(v => v.trim()).filter(Boolean).forEach(value => {
          const optionLabel = document.createElement('label');
          optionLabel.className = 'd-flex gap-2 align-items-center';
          const option = document.createElement('input');
          option.type = type; option.name = `preview-answer-${index}`; option.value = value;
          optionLabel.append(option, document.createTextNode(value)); field.appendChild(optionLabel);
        });
        content.appendChild(field); return;
      }
      if (['matrix', 'matrix_multi', 'ranking'].includes(type)) {
        field.appendChild(label);
        const choices = row.querySelector('.survey-options').value.split('\n').map(v => v.trim()).filter(Boolean);
        if (type === 'ranking') {
          choices.forEach((_, rank) => {
            const line = document.createElement('label'); line.textContent = `Rank ${rank + 1}`;
            const select = document.createElement('select'); select.className = 'form-select';
            ['', ...choices].forEach(choice => { const option = document.createElement('option'); option.textContent = choice || 'Choose an option'; select.appendChild(option); });
            line.appendChild(select); field.appendChild(line);
          });
        } else {
          const wrapper = document.createElement('div'); wrapper.className = 'table-responsive';
          const table = document.createElement('table'); table.className = 'table survey-grid';
          const head = table.createTHead().insertRow();
          ['', ...choices].forEach(choice => { const th = document.createElement('th'); th.textContent = choice; head.appendChild(th); });
          const body = table.createTBody();
          row.querySelector('.survey-rows').value.split('\n').map(v => v.trim()).filter(Boolean).forEach((text, r) => {
            const tr = body.insertRow(); const th = document.createElement('th'); th.textContent = text; tr.appendChild(th);
            choices.forEach(choice => { const td = tr.insertCell(); const input = document.createElement('input'); input.type = type === 'matrix' ? 'radio' : 'checkbox'; input.name = `preview-grid-${index}-${r}`; input.setAttribute('aria-label', `${text}: ${choice}`); td.appendChild(input); });
          });
          wrapper.appendChild(table); field.appendChild(wrapper);
        }
        content.appendChild(field); return;
      }
      const input = document.createElement(isSelect ? 'select' : type === 'textarea' ? 'textarea' : 'input');
      input.className = isSelect ? 'form-select' : 'form-control';
      input.id = `preview-question-${index}`;
      label.htmlFor = input.id;
      if (isSelect) {
        let values;
        if (choiceTypes.includes(type)) values = row.querySelector('.survey-options').value.split('\n').map(v => v.trim()).filter(Boolean);
        else if (type === 'yes_no') values = ['Yes', 'No'];
        else values = Array.from({length: (['rating10', 'nps'].includes(type) ? 10 : type === 'likert7' ? 7 : 5) - scales[type] + 1}, (_, i) => String(i + scales[type]));
        if (type === 'checkbox') input.multiple = true;
        else values.unshift('');
        values.forEach(value => {
          const option = document.createElement('option'); option.value = value;
          option.textContent = value || 'Choose an answer'; input.appendChild(option);
        });
      } else if (type === 'textarea') input.rows = 3;
      else {
        input.type = ['number', 'date', 'email', 'url', 'time'].includes(type) ? type : type === 'phone' ? 'tel' : type === 'slider' ? 'range' : type === 'consent' ? 'checkbox' : type === 'file' ? 'file' : 'text';
        if (type === 'file') input.accept = '.pdf,.docx,.doc';
        if (type === 'slider') { input.min = '0'; input.max = '100'; input.value = '50'; }
      }
      field.append(label, input);
      content.appendChild(field);
    });
    dialog.showModal();
  });
  document.querySelector('#close-preview').addEventListener('click', () => dialog.close());
  document.querySelector('#close-preview-bottom').addEventListener('click', () => dialog.close());
})();
