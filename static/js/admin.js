/* Administrator dashboard and scholarship/student/application management. */
(function () {
  'use strict';
  if (!window.SM) return;

  function val(id) { var el = document.getElementById(id); return el ? el.value.trim() : ''; }
  function checked(name) { return Array.from(document.querySelectorAll('input[name="' + name + '"]:checked')).map(function (el) { return el.value; }); }
  function numOrEmpty(v) { return v === '' ? '' : Number(v); }

  function addConditionRow(data) {
    var container = document.getElementById('conditionsContainer');
    if (!container) return;
    var row = document.createElement('div');
    row.className = 'condition-row';
    row.innerHTML = '<input class="form-control form-control-sm cond-description" placeholder="Description" value="' + SM.escapeHtml((data && data.description) || '') + '">' +
      '<input class="form-control form-control-sm cond-field" placeholder="Field" value="' + SM.escapeHtml((data && data.field) || '') + '">' +
      '<select class="form-select form-select-sm cond-operator"><option>eq</option><option>ne</option><option>gte</option><option>lte</option><option>in</option></select>' +
      '<input class="form-control form-control-sm cond-value" placeholder="Value" value="' + SM.escapeHtml((data && data.value != null) ? data.value : '') + '">' +
      '<button type="button" class="btn btn-sm btn-outline-danger cond-remove"><i class="bi bi-x"></i></button>';
    if (data && data.operator) row.querySelector('.cond-operator').value = data.operator;
    row.querySelector('.cond-remove').addEventListener('click', function () { row.remove(); });
    container.appendChild(row);
  }

  function collectForm() {
    var conditions = Array.from(document.querySelectorAll('#conditionsContainer .condition-row')).map(function (row) {
      return {
        description: row.querySelector('.cond-description').value,
        field: row.querySelector('.cond-field').value,
        operator: row.querySelector('.cond-operator').value,
        value: row.querySelector('.cond-value').value
      };
    }).filter(function (condition) { return condition.description; });
    return {
      scholarship_name: val('scholarship_name'), provider_name: val('provider_name'), description: val('description'),
      scholarship_category: val('scholarship_category'), education_levels: checked('education_levels'),
      eligible_courses: val('eligible_courses'), eligible_states: val('eligible_states'),
      eligible_categories: checked('eligible_categories'), eligible_genders: checked('eligible_genders'),
      minimum_percentage: numOrEmpty(val('minimum_percentage')), maximum_family_income: numOrEmpty(val('maximum_family_income')),
      award_amount: val('award_amount'), application_start_date: val('application_start_date'),
      application_deadline: val('application_deadline'), required_documents: val('required_documents'),
      official_application_url: val('official_application_url'), official_source_url: val('official_source_url'),
      eligibility_conditions: conditions, verification_status: val('verification_status'),
      is_active: val('is_active') === 'true', verification_notes: val('verification_notes')
    };
  }

  function fillForm(s) {
    ['scholarship_name', 'provider_name', 'description', 'scholarship_category', 'award_amount', 'eligible_courses',
      'eligible_states', 'minimum_percentage', 'maximum_family_income', 'application_start_date', 'application_deadline',
      'required_documents', 'official_application_url', 'official_source_url', 'verification_status', 'verification_notes'
    ].forEach(function (field) {
      var el = document.getElementById(field);
      if (el && s[field] != null) el.value = String(s[field]).slice(0, 10);
    });
    var dateFields = ['application_start_date', 'application_deadline'];
    dateFields.forEach(function (field) {
      var el = document.getElementById(field);
      if (el && s[field]) el.value = String(s[field]).slice(0, 10);
    });
    ['education_levels', 'eligible_categories', 'eligible_genders'].forEach(function (name) {
      document.querySelectorAll('input[name="' + name + '"]').forEach(function (el) {
        el.checked = (s[name] || []).indexOf(el.value) >= 0;
      });
    });
    document.getElementById('is_active').value = s.is_active ? 'true' : 'false';
    document.getElementById('conditionsContainer').innerHTML = '';
    (s.eligibility_conditions || []).forEach(addConditionRow);
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('addCondition')) {
      document.getElementById('addCondition').addEventListener('click', function () { addConditionRow(); });
    }

    if (document.getElementById('statTotal')) {
      SM.api('/api/admin/dashboard').then(function (response) {
        var d = response.data;
        document.getElementById('statTotal').textContent = d.total_scholarships;
        document.getElementById('statActive').textContent = d.active_scholarships;
        document.getElementById('statVerified').textContent = d.verified_scholarships;
        document.getElementById('statStudents').textContent = d.student_accounts;
        document.getElementById('recentScholarships').innerHTML = d.recent_scholarships.length
          ? '<div class="list-group list-group-flush">' + d.recent_scholarships.map(function (s) {
            return '<div class="list-group-item px-0"><div class="d-flex justify-content-between"><a class="small fw-semibold" href="/scholarships/' + SM.escapeHtml(s._id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' +
              '<span class="badge bg-light text-dark border">' + SM.escapeHtml(s.verification_status) + '</span></div><div class="meta-line">' + SM.escapeHtml(s.provider_name) + '</div></div>';
          }).join('') + '</div>' : '<p class="text-muted small">No scholarships have been added yet.</p>';
        document.getElementById('recentUsers').innerHTML = d.recent_users.length
          ? d.recent_users.map(function (u) {
            return '<div class="d-flex justify-content-between border-bottom py-2 small"><span>' + SM.escapeHtml(u.full_name) + '</span><span class="text-muted">' + SM.escapeHtml(u.email) + '</span></div>';
          }).join('') : '<p class="text-muted small">No accounts yet.</p>';
        SM.hide('adminLoading'); SM.show('adminContent');
      }).catch(function (error) { SM.hide('adminLoading'); SM.alert('adminAlert', SM.errorText(error), 'danger'); });
    }

    if (document.getElementById('adminRows') && document.querySelector('th')) {
      var page = 1;
      var isScholarships = !!document.getElementById('level');
      var isStudents = !!document.querySelector('#adminRows') && window.location.pathname.indexOf('/admin/students') === 0;
      var isApplications = window.location.pathname.indexOf('/admin/applications') === 0;

      async function loadAdmin() {
        SM.hide('adminTableCard'); SM.show('adminLoading');
        var params = new URLSearchParams({ page: page, limit: 20 });
        var q = val('q'); if (q) params.set(isApplications ? 'search' : 'q', q);
        if (document.getElementById('status') && val('status')) params.set('status', val('status'));
        if (isScholarships && val('level')) params.set('level', val('level'));
        var url = isScholarships ? '/api/admin/scholarships' : (isStudents ? '/api/admin/students' : '/api/admin/applications');
        try {
          var response = await SM.api(url + '?' + params.toString());
          var items = response.data.items || [];
          var rows = document.getElementById('adminRows');
          if (isScholarships) {
            rows.innerHTML = items.length ? items.map(function (s) {
              return '<tr><td><a class="fw-semibold small" href="/scholarships/' + SM.escapeHtml(s._id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' +
                '<div class="meta-line">' + SM.escapeHtml(s.scholarship_category || '') + '</div></td>' +
                '<td class="small">' + SM.escapeHtml(s.provider_name) + '</td>' +
                '<td><span class="badge ' + (s.is_active ? 'bg-success' : 'bg-secondary') + '">' + (s.is_active ? 'Active' : 'Inactive') + '</span> ' +
                '<span class="badge bg-light text-dark border">' + SM.escapeHtml(s.verification_status) + '</span></td>' +
                '<td class="small">' + SM.formatDate(s.application_deadline) + '</td>' +
                '<td class="text-end"><div class="btn-group btn-group-sm">' +
                '<a class="btn btn-outline-secondary" href="/admin/scholarships/' + SM.escapeHtml(s._id) + '/edit">Edit</a>' +
                '<button class="btn btn-outline-primary" data-verify="' + SM.escapeHtml(s._id) + '">Verify</button>' +
                '<button class="btn btn-outline-secondary" data-toggle="' + SM.escapeHtml(s._id) + '" data-active="' + s.is_active + '">' + (s.is_active ? 'Deactivate' : 'Activate') + '</button>' +
                '<button class="btn btn-outline-danger" data-delete="' + SM.escapeHtml(s._id) + '">Delete</button></div></td></tr>';
            }).join('') : '<tr><td colspan="5" class="text-center text-muted py-4">No scholarship records found.</td></tr>';
            document.getElementById('adminTotal').textContent = response.data.total + ' scholarships';
          } else if (isStudents) {
            rows.innerHTML = items.length ? items.map(function (u) {
              return '<tr><td class="small fw-semibold">' + SM.escapeHtml(u.full_name) + '</td><td class="small">' + SM.escapeHtml(u.email) + '</td>' +
                '<td><span class="badge ' + (u.is_active ? 'bg-success' : 'bg-danger') + '">' + (u.is_active ? 'Active' : 'Inactive') + '</span></td>' +
                '<td class="small">' + SM.formatDate(u.created_at) + '</td><td class="text-end"><div class="btn-group btn-group-sm">' +
                '<button class="btn btn-outline-secondary" data-user-toggle="' + SM.escapeHtml(u.id) + '" data-active="' + u.is_active + '">' + (u.is_active ? 'Disable' : 'Enable') + '</button>' +
                '<button class="btn btn-outline-danger" data-user-delete="' + SM.escapeHtml(u.id) + '">Delete</button></div></td></tr>';
            }).join('') : '<tr><td colspan="5" class="text-center text-muted py-4">No students found.</td></tr>';
          } else {
            rows.innerHTML = items.length ? items.map(function (a) {
              return '<tr><td class="small">' + SM.escapeHtml(a.application_reference) + '</td><td class="small">' +
                SM.escapeHtml((a.scholarship || {}).scholarship_name || '') + '</td>' +
                '<td><select class="form-select form-select-sm admin-app-status" data-id="' + SM.escapeHtml(a._id) + '">' +
                ['Interested', 'Preparing Documents', 'Ready to Apply', 'Applied', 'Under Review', 'Approved', 'Rejected'].map(function (s) {
                  return '<option ' + (s === a.application_status ? 'selected' : '') + '>' + s + '</option>';
                }).join('') + '</select></td><td class="small">' + SM.formatDate(a.application_date) + '</td>' +
                '<td class="text-end"><button class="btn btn-sm btn-primary admin-app-save" data-id="' + SM.escapeHtml(a._id) + '">Save</button></td></tr>';
            }).join('') : '<tr><td colspan="5" class="text-center text-muted py-4">No application records found.</td></tr>';
          }
          SM.hide('adminLoading'); SM.show('adminTableCard');
          bindAdminActions();
        } catch (error) { SM.hide('adminLoading'); SM.alert('adminAlert', SM.errorText(error), 'danger'); }
      }

      function bindAdminActions() {
        document.querySelectorAll('[data-verify]').forEach(function (button) {
          button.addEventListener('click', async function () {
            try {
              await SM.api('/api/admin/scholarships/' + button.dataset.verify + '/verify', { method: 'POST', body: { notes: 'Verified by administrator against official source' } });
              SM.toast('Scholarship verified', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        document.querySelectorAll('[data-toggle]').forEach(function (button) {
          button.addEventListener('click', async function () {
            try {
              await SM.api('/api/admin/scholarships/' + button.dataset.toggle + '/status', { method: 'PATCH', body: { is_active: button.dataset.active !== 'true' } });
              SM.toast('Status updated', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        document.querySelectorAll('[data-delete]').forEach(function (button) {
          button.addEventListener('click', async function () {
            if (!await SM.confirm('Delete this scholarship and its related records?')) return;
            try {
              await SM.api('/api/scholarships/' + button.dataset.delete, { method: 'DELETE' });
              SM.toast('Scholarship deleted', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        document.querySelectorAll('[data-user-toggle]').forEach(function (button) {
          button.addEventListener('click', async function () {
            try {
              await SM.api('/api/admin/students/' + button.dataset.userToggle, { method: 'PATCH', body: { is_active: button.dataset.active !== 'true' } });
              SM.toast('Student account updated', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        document.querySelectorAll('[data-user-delete]').forEach(function (button) {
          button.addEventListener('click', async function () {
            if (!await SM.confirm('Delete this student account and all of its records?')) return;
            try {
              await SM.api('/api/admin/students/' + button.dataset.userDelete, { method: 'DELETE' });
              SM.toast('Student deleted', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        document.querySelectorAll('.admin-app-save').forEach(function (button) {
          button.addEventListener('click', async function () {
            try {
              var status = document.querySelector('.admin-app-status[data-id="' + button.dataset.id + '"]').value;
              await SM.api('/api/admin/applications/' + button.dataset.id, { method: 'PUT', body: { application_status: status } });
              SM.toast('Application updated', 'success'); loadAdmin();
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
      }

      if (document.getElementById('applyFilters')) document.getElementById('applyFilters').addEventListener('click', function () { page = 1; loadAdmin(); });
      if (document.getElementById('resetFilters')) document.getElementById('resetFilters').addEventListener('click', function () {
        var form = this.closest('.card'); form.querySelectorAll('input,select').forEach(function (el) { el.value = ''; }); page = 1; loadAdmin();
      });
      loadAdmin();
    }

    var form = document.getElementById('scholarshipForm');
    if (form) {
      var editId = window.location.pathname.match(/\/admin\/scholarships\/([^/]+)\/edit/);
      if (editId) {
        SM.api('/api/scholarships/' + editId[1]).then(function (response) {
          fillForm(response.data); SM.hide('formLoading'); SM.show('formCard');
        }).catch(function (error) { SM.hide('formLoading'); SM.alert('adminAlert', SM.errorText(error), 'danger'); });
      }
      form.addEventListener('submit', async function (event) {
        event.preventDefault();
        SM.clearAlert('adminAlert'); SM.applyErrors(form, []);
        var button = document.getElementById('scholarshipSubmit');
        SM.setBusy(button, true);
        try {
          var result = editId
            ? await SM.api('/api/scholarships/' + editId[1], { method: 'PUT', body: collectForm() })
            : await SM.api('/api/scholarships', { method: 'POST', body: collectForm() });
          SM.toast(result.message, 'success');
          window.location.href = '/admin/scholarships';
        } catch (error) {
          SM.applyErrors(form, error.errors); SM.alert('adminAlert', SM.errorText(error), 'danger');
          SM.setBusy(button, false, editId ? 'Save changes' : 'Create scholarship');
        }
      });
    }
  });
})();
