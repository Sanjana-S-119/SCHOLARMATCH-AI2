/* Scholarship discovery, details, eligibility checks and bookmarks. */
(function () {
  'use strict';
  if (!window.SM) return;

  function queryFromFilters() {
    var params = new URLSearchParams();
    ['q', 'level', 'category', 'state', 'status', 'income', 'percentage', 'sort'].forEach(function (field) {
      var el = document.getElementById(field);
      if (el && el.value.trim()) params.set(field, el.value.trim());
    });
    return params;
  }

  function cardHtml(s) {
    var status = s.is_open
      ? '<span class="badge bg-success-subtle text-success">Open</span> '
      : (s.is_expired ? '<span class="badge bg-secondary">Expired</span> ' : '');
    var verified = s.verification_status === 'verified'
      ? '<span class="badge bg-primary-subtle text-primary"><i class="bi bi-shield-check me-1"></i>Verified</span>' : '';
    return '<div class="col-md-6 col-xl-4"><div class="card scholarship-card"><div class="card-body">' +
      '<div class="d-flex flex-wrap gap-2 mb-2">' + status + verified + '</div>' +
      '<h5 class="card-title">' + SM.escapeHtml(s.scholarship_name) + '</h5>' +
      '<div class="meta-line mb-2"><i class="bi bi-building me-1"></i>' + SM.escapeHtml(s.provider_name || '') + '</div>' +
      '<p class="small text-muted clamp-3">' + SM.escapeHtml((s.description || '').slice(0, 180)) + '</p>' +
      '<div class="small mb-3"><div><strong>Award:</strong> ' + SM.escapeHtml(s.award_amount || 'Not specified') + '</div>' +
      '<div><strong>Deadline:</strong> ' + SM.formatDate(s.application_deadline) + '</div>' +
      '<div><strong>Eligible levels:</strong> ' + SM.escapeHtml((s.education_levels || []).join(', ') || 'Any') + '</div></div>' +
      '<a class="btn btn-sm btn-primary" href="/scholarships/' + SM.escapeHtml(s._id) + '">View details &amp; eligibility</a>' +
      '</div></div></div>';
  }

  async function loadList(page) {
    var params = queryFromFilters();
    params.set('page', page || 1);
    SM.hide('scholarshipGrid'); SM.show('scholarshipLoading');
    try {
      var response = await SM.api('/api/scholarships?' + params.toString());
      var data = response.data;
      var setCount = document.getElementById('resultCount');
      if (setCount) setCount.textContent = data.total + ' result' + (data.total === 1 ? '' : 's');
      var grid = document.getElementById('scholarshipGrid');
      grid.innerHTML = data.items.length ? data.items.map(cardHtml).join('') :
        '<div class="col-12"><div class="empty-state py-5 text-center"><i class="bi bi-search"></i>' +
        '<h5 class="mt-3">No scholarships found</h5><p class="text-muted">No verified records match these filters. Try changing them, or check back after an administrator publishes opportunities.</p></div></div>';
      SM.hide('scholarshipLoading'); SM.show('scholarshipGrid');
      var pagination = document.getElementById('pagination');
      if (data.pages > 1) {
        var html = '';
        for (var i = 1; i <= data.pages; i++) {
          html += '<li class="page-item ' + (i === data.page ? 'active' : '') + '"><button class="page-link" data-page="' + i + '">' + i + '</button></li>';
        }
        pagination.innerHTML = html;
        SM.show('paginationNav');
      } else { SM.hide('paginationNav'); }
    } catch (error) {
      SM.hide('scholarshipLoading'); SM.alert('scholarshipAlert', SM.errorText(error), 'danger');
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('filterForm')) {
      loadList(1);
      document.getElementById('filterForm').addEventListener('submit', function (event) { event.preventDefault(); loadList(1); });
      document.getElementById('resetFilters').addEventListener('click', function () {
        document.getElementById('filterForm').reset(); loadList(1);
      });
      document.getElementById('pagination').addEventListener('click', function (event) {
        if (event.target.dataset.page) loadList(Number(event.target.dataset.page));
      });
    }

    if (document.getElementById('detailContent')) {
      var id = window.location.pathname.split('/').filter(Boolean).pop();
      var detail = null;
      var facts = [
        ['Award', 'award_amount'], ['Category', 'scholarship_category'], ['Education levels', 'education_levels'],
        ['Minimum %', 'minimum_percentage'], ['Max family income', 'maximum_family_income'],
        ['Start date', 'application_start_date'], ['Deadline', 'application_deadline'],
        ['Verified on', 'verified_at'], ['Last updated', 'updated_at']
      ];

      function factValue(s, field) {
        var value = s[field];
        if (field === 'application_start_date' || field === 'application_deadline' || field === 'verified_at' || field === 'updated_at') return SM.formatDate(value);
        if (Array.isArray(value)) return value.join(', ') || 'Any';
        return value == null || value === '' ? 'Not specified' : value;
      }

      function renderDetail(s) {
        detail = s;
        document.getElementById('detailName').textContent = s.scholarship_name;
        document.getElementById('detailProvider').textContent = 'by ' + (s.provider_name || '—');
        document.getElementById('detailDescription').textContent = s.description || '';
        var badges = '<span class="badge ' + (s.is_open ? 'bg-success' : 'bg-secondary') + '">' + (s.is_open ? 'Open now' : (s.is_expired ? 'Expired' : 'Not open')) + '</span>' +
          '<span class="badge bg-primary-subtle text-primary"><i class="bi bi-shield-check me-1"></i>' + SM.escapeHtml(s.verification_status || 'pending') + '</span>' +
          '<span class="badge bg-light text-dark border">Verified: ' + SM.formatDate(s.verified_at) + '</span>';
        document.getElementById('detailBadges').innerHTML = badges;
        document.getElementById('detailFacts').innerHTML = facts.map(function (pair) {
          return '<dt class="col-5">' + pair[0] + '</dt><dd class="col-7">' + SM.escapeHtml(String(factValue(s, pair[1]))) + '</dd>';
        }).join('');
        document.getElementById('detailEligibility').innerHTML =
          '<div class="small"><div><strong>Levels:</strong> ' + SM.escapeHtml((s.education_levels || []).join(', ') || 'Any') + '</div>' +
          '<div><strong>Courses:</strong> ' + SM.escapeHtml((s.eligible_courses || []).join(', ') || 'Any') + '</div>' +
          '<div><strong>States:</strong> ' + SM.escapeHtml((s.eligible_states || []).join(', ') || 'All India') + '</div>' +
          '<div><strong>Categories:</strong> ' + SM.escapeHtml((s.eligible_categories || []).join(', ') || 'Any') + '</div>' +
          '<div><strong>Gender requirement:</strong> ' + SM.escapeHtml((s.eligible_genders || []).join(', ') || 'Not applicable') + '</div></div>';
        document.getElementById('detailConditions').innerHTML = (s.eligibility_conditions || []).length
          ? '<ul class="reason-list">' + s.eligibility_conditions.map(function (c) { return '<li>' + SM.escapeHtml(c.description) + '</li>'; }).join('') + '</ul>'
          : '<p class="small text-muted mb-0">No additional conditions configured.</p>';
        document.getElementById('detailDocuments').innerHTML = (s.required_documents || []).length
          ? '<ul class="reason-list">' + s.required_documents.map(function (d) { return '<li>' + SM.escapeHtml(d) + '</li>'; }).join('') + '</ul>'
          : '<p class="small text-muted mb-0">No document list supplied; verify on the official source.</p>';
        var links = '';
        if (s.official_source_url) links += '<a class="btn btn-sm btn-outline-secondary" target="_blank" rel="noopener" href="' + SM.escapeHtml(s.official_source_url) + '"><i class="bi bi-link-45deg me-1"></i>Official source</a>';
        if (s.official_application_url) links += '<a class="btn btn-sm btn-primary" target="_blank" rel="noopener" href="' + SM.escapeHtml(s.official_application_url) + '"><i class="bi bi-box-arrow-up-right me-1"></i>Apply on official site</a>';
        if (!links) links = '<p class="small text-muted">Official links are not available for this record.</p>';
        document.getElementById('detailLinks').innerHTML = links;
        var saveBtn = document.getElementById('saveBtn');
        if (saveBtn) saveBtn.innerHTML = s.is_saved ? '<i class="bi bi-bookmark-check me-1"></i>Saved' : '<i class="bi bi-bookmark me-1"></i>Save';
        var trackBtn = document.getElementById('trackBtn');
        if (trackBtn && s.application) trackBtn.innerHTML = '<i class="bi bi-clipboard-check me-1"></i>Tracking: ' + SM.escapeHtml(s.application.application_status);
        SM.hide('detailLoading'); SM.show('detailContent');
      }

      SM.api('/api/scholarships/' + encodeURIComponent(id)).then(function (response) { renderDetail(response.data); })
        .catch(function (error) { SM.hide('detailLoading'); SM.alert('detailAlert', SM.errorText(error), 'danger'); });

      document.getElementById('checkBtn').addEventListener('click', async function () {
        var button = this;
        SM.setBusy(button, true);
        try {
          var response = await SM.api('/api/scholarships/' + encodeURIComponent(id) + '/check', { method: 'POST', body: {} });
          var r = response.data;
          var cls = r.eligibility_status === 'eligible' ? 'success' : (r.eligibility_status === 'ineligible' ? 'danger' : 'warning');
          document.getElementById('eligibilityResult').innerHTML = '<div class="alert alert-' + cls + '">' +
            '<strong>' + r.matching_score + '% match</strong> — ' + SM.escapeHtml(r.eligibility_status.replace('_', ' ')) +
            ' <span class="small">(' + SM.escapeHtml(r.method) + ', no guarantee)</span></div>' +
            '<h6 class="small">Why it matches</h6><ul class="reason-list">' + r.matching_reasons.map(function (x) { return '<li>' + SM.escapeHtml(x) + '</li>'; }).join('') + '</ul>' +
            '<h6 class="small mt-3">Still to verify</h6><ul class="missing-list">' + r.missing_requirements.map(function (x) { return '<li>' + SM.escapeHtml(x) + '</li>'; }).join('') + '</ul>';
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        finally { SM.setBusy(button, false, 'Check my eligibility'); }
      });

      document.getElementById('saveBtn').addEventListener('click', async function () {
        var button = this;
        SM.setBusy(button, true);
        try {
          if (detail && detail.is_saved) {
            var saved = await SM.api('/api/saved-scholarships');
            var entry = (saved.data || []).find(function (item) { return String(item.scholarship_id) === String(id); });
            if (entry) await SM.api('/api/saved-scholarships/' + entry._id, { method: 'DELETE' });
            detail.is_saved = false;
            SM.toast('Bookmark removed', 'success');
          } else {
            await SM.api('/api/saved-scholarships', { method: 'POST', body: { scholarship_id: id } });
            detail.is_saved = true;
            SM.toast('Scholarship saved', 'success');
          }
          var label = detail.is_saved ? 'Saved' : 'Save';
          button.innerHTML = '<i class="bi ' + (detail.is_saved ? 'bi-bookmark-check' : 'bi-bookmark') + ' me-1"></i><span class="btn-label">' + label + '</span>';
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        finally { SM.setBusy(button, false, detail && detail.is_saved ? 'Saved' : 'Save'); }
      });

      document.getElementById('trackBtn').addEventListener('click', async function () {
        if (detail && detail.application) { window.location.href = '/applications'; return; }
        var ok = await SM.confirm('Create a private tracking record for this scholarship? This does not submit an external application.');
        if (!ok) return;
        SM.setBusy(this, true);
        try {
          await SM.api('/api/applications', { method: 'POST', body: { scholarship_id: id, notes: '' } });
          SM.toast('Tracking record created', 'success');
          window.location.href = '/applications';
        } catch (error) { SM.toast(SM.errorText(error), 'error'); SM.setBusy(this, false, 'Track application'); }
      });
    }
  });
})();
