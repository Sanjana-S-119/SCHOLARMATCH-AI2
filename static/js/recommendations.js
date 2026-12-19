/* Recommendation list and saved scholarship pages. */
(function () {
  'use strict';
  if (!window.SM) return;

  function emptyState(title, message, icon) {
    return '<div class="col-12"><div class="empty-state py-5 text-center"><i class="bi ' + icon + '"></i>' +
      '<h5 class="mt-3">' + SM.escapeHtml(title) + '</h5><p class="text-muted">' + SM.escapeHtml(message) + '</p>' +
      '<a class="btn btn-sm btn-primary" href="/dashboard">Complete your profile</a></div></div>';
  }

  function listHtml(items) {
    return items.map(function (rec) {
      var s = rec.scholarship || {};
      var statusClass = rec.eligibility_status === 'eligible' ? 'success' : (rec.eligibility_status === 'ineligible' ? 'danger' : 'warning');
      return '<div class="col-md-6 col-xl-4"><div class="card scholarship-card h-100"><div class="card-body">' +
        '<div class="d-flex justify-content-between align-items-start gap-2">' +
        '<span class="badge bg-' + statusClass + '">' + SM.escapeHtml(rec.eligibility_status) + '</span>' +
        '<span class="score-ring">' + rec.matching_score + '%</span></div>' +
        '<h5 class="card-title mt-3">' + (s.id ? '<a href="/scholarships/' + SM.escapeHtml(s.id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' : SM.escapeHtml(s.scholarship_name || 'Scholarship unavailable')) + '</h5>' +
        '<div class="meta-line mb-2">' + SM.escapeHtml(s.provider_name || '') + ' &middot; Deadline ' + SM.formatDate(s.application_deadline) + '</div>' +
        '<h6 class="small">Why this matches</h6><ul class="reason-list">' + (rec.matching_reasons || []).map(function (r) { return '<li>' + SM.escapeHtml(r) + '</li>'; }).join('') + '</ul>' +
        '<h6 class="small mt-3">Still needs verification</h6><ul class="missing-list">' + (rec.missing_requirements || []).map(function (r) { return '<li>' + SM.escapeHtml(r) + '</li>'; }).join('') + '</ul>' +
        '<div class="small text-muted mt-3"><i class="bi bi-robot me-1"></i>' + SM.escapeHtml(rec.recommendation_method) + ' &middot; ' + SM.formatDate(rec.generated_at) + '</div>' +
        '<p class="small text-danger mt-2 mb-0">Not a guarantee of eligibility.</p></div></div></div>';
    }).join('');
  }

  document.addEventListener('DOMContentLoaded', async function () {
    if (document.getElementById('recList')) {
      async function load() {
        var status = document.getElementById('statusFilter').value;
        SM.hide('recList'); SM.show('recLoading');
        try {
          var response = await SM.api('/api/recommendations' + (status ? '?status=' + encodeURIComponent(status) : ''));
          var items = response.data.items || [];
          document.getElementById('recCount').textContent = response.data.total + ' recommendations';
          var methods = Array.from(new Set(items.map(function (r) { return r.recommendation_method; })));
          document.getElementById('methodBadge').textContent = 'Method: ' + (methods.length ? methods.join(', ') : 'none yet');
          document.getElementById('recList').innerHTML = items.length ? listHtml(items) : emptyState(
            'No recommendations yet', 'Complete your profile and education details, then generate matches.', 'bi-stars');
          SM.hide('recLoading'); SM.show('recList');
        } catch (error) { SM.hide('recLoading'); SM.alert('recAlert', SM.errorText(error), 'danger'); }
      }
      document.getElementById('statusFilter').addEventListener('change', load);
      document.getElementById('generateBtn').addEventListener('click', async function () {
        var button = this; SM.setBusy(button, true);
        try {
          var result = await SM.api('/api/recommendations/generate', { method: 'POST', body: {} });
          SM.toast('Generated ' + result.data.generated + ' recommendations using ' + result.data.method, 'success');
          await load();
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        finally { SM.setBusy(button, false, 'Generate fresh recommendations'); }
      });
      load();
    }

    if (document.getElementById('savedList')) {
      try {
        var response = await SM.api('/api/saved-scholarships');
        var items = response.data || [];
        document.getElementById('savedList').innerHTML = items.length ? items.map(function (item) {
          var s = item.scholarship || {};
          return '<div class="col-md-6 col-xl-4"><div class="card scholarship-card h-100"><div class="card-body">' +
            '<div class="d-flex justify-content-between"><span class="badge bg-primary-subtle text-primary">Saved</span>' +
            '<button class="btn btn-sm btn-outline-danger" data-id="' + SM.escapeHtml(item._id) + '"><i class="bi bi-trash"></i></button></div>' +
            '<h5 class="card-title mt-3">' + (s._id ? '<a href="/scholarships/' + SM.escapeHtml(s._id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' : 'Unavailable') + '</h5>' +
            '<div class="meta-line">' + SM.escapeHtml(s.provider_name || '') + '</div>' +
            '<p class="small text-muted clamp-3">' + SM.escapeHtml((s.description || '').slice(0, 160)) + '</p>' +
            '<div class="small">Deadline: ' + SM.formatDate(s.application_deadline) + '</div></div></div></div>';
        }).join('') : emptyState('No saved scholarships', 'Open a scholarship and use the Save button to bookmark it here.', 'bi-bookmark');
        document.querySelectorAll('#savedList button[data-id]').forEach(function (button) {
          button.addEventListener('click', async function () {
            if (!await SM.confirm('Remove this bookmark?')) return;
            try {
              await SM.api('/api/saved-scholarships/' + button.dataset.id, { method: 'DELETE' });
              button.closest('.col-md-6').remove();
              SM.toast('Bookmark removed', 'success');
            } catch (error) { SM.toast(SM.errorText(error), 'error'); }
          });
        });
        SM.hide('savedLoading'); SM.show('savedList');
      } catch (error) { SM.hide('savedLoading'); SM.alert('savedAlert', SM.errorText(error), 'danger'); }
    }
  });
})();
