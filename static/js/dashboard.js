/* Live student dashboard: every number comes from /api/student/dashboard. */
(function () {
  'use strict';
  if (!window.SM) return;

  function setText(id, value) { var el = document.getElementById(id); if (el) el.textContent = value; }

  function renderDashboard(data) {
    setText('welcomeName', (data.user.full_name || 'student').split(' ')[0]);
    var counts = data.counts || {};
    setText('statEligible', counts.eligible_scholarships || 0);
    setText('statMatches', counts.matching_recommendations || 0);
    setText('statSaved', counts.saved || 0);
    setText('statApplications', counts.applications || 0);

    var profile = data.profile || {};
    setText('profilePercent', (profile.percentage || 0) + '%');
    var bar = document.getElementById('profileProgressBar');
    if (bar) bar.style.width = (profile.percentage || 0) + '%';
    var missing = document.getElementById('missingFields');
    if (missing) {
      missing.innerHTML = (profile.missing_fields || []).length
        ? profile.missing_fields.map(function (field) {
          return '<li><i class="bi bi-dot"></i>' + SM.escapeHtml(field.replace(/_/g, ' ')) + '</li>';
        }).join('')
        : '<li class="text-success"><i class="bi bi-check-circle me-1"></i>Profile complete</li>';
    }
    var education = data.education || {};
    var edu = document.getElementById('educationSummary');
    if (edu) {
      edu.innerHTML = [
        ['Level', education.education_level], ['Course', education.course_name],
        ['Percentage', education.percentage != null ? education.percentage + '%' : ''],
        ['Year', education.current_year]
      ].filter(function (pair) { return pair[1]; }).map(function (pair) {
        return '<div class="d-flex justify-content-between"><span>' + pair[0] + '</span><strong>' + SM.escapeHtml(pair[1]) + '</strong></div>';
      }).join('') || 'No education details saved yet.';
    }

    var statuses = data.application_statuses || {};
    var statusEl = document.getElementById('applicationStatusList');
    if (statusEl) {
      statusEl.innerHTML = Object.keys(statuses).length
        ? Object.keys(statuses).map(function (status) {
          return '<div class="d-flex justify-content-between border-bottom py-1 small"><span>' + SM.escapeHtml(status) +
            '</span><span class="badge bg-primary-subtle text-primary">' + statuses[status] + '</span></div>';
        }).join('')
        : '<div class="empty-state py-4 text-center"><i class="bi bi-clipboard"></i><p class="text-muted small mt-2 mb-0">No application records yet. Track one from a scholarship page.</p></div>';
    }

    var recs = data.recommendations || [];
    var recEl = document.getElementById('recommendationsList');
    if (recEl) {
      recEl.innerHTML = recs.length
        ? recs.map(function (rec) {
          var s = rec.scholarship || {};
          return '<div class="border-bottom py-2"><div class="d-flex justify-content-between gap-2">' +
            '<a class="fw-semibold small" href="/scholarships/' + SM.escapeHtml(s.id) + '">' + SM.escapeHtml(s.scholarship_name) + '</a>' +
            '<span class="score-ring small">' + rec.matching_score + '%</span></div>' +
            '<div class="meta-line">' + SM.escapeHtml(s.provider_name || '') + ' &middot; <span class="text-uppercase">' +
            SM.escapeHtml(rec.eligibility_status) + '</span></div></div>';
        }).join('')
        : '<div class="empty-state py-4 text-center"><i class="bi bi-stars"></i><p class="text-muted small mt-2 mb-0">No recommendations yet. Complete your profile, then generate matches.</p></div>';
    }

    var recent = data.recent_scholarships || [];
    var recentEl = document.getElementById('recentScholarships');
    if (recentEl) {
      recentEl.innerHTML = recent.length
        ? '<div class="list-group list-group-flush">' + recent.map(function (s) {
          return '<a class="list-group-item list-group-item-action px-0" href="/scholarships/' + SM.escapeHtml(s._id) + '">' +
            '<div class="d-flex justify-content-between"><strong class="small">' + SM.escapeHtml(s.scholarship_name) + '</strong>' +
            '<span class="badge bg-success-subtle text-success">Verified</span></div>' +
            '<div class="meta-line">' + SM.escapeHtml(s.provider_name || '') + ' &middot; Deadline ' + SM.formatDate(s.application_deadline) + '</div></a>';
        }).join('') + '</div>'
        : '<div class="empty-state py-4 text-center"><i class="bi bi-inbox"></i><p class="text-muted small mt-2 mb-0">No verified scholarships have been added yet. Check back after an administrator publishes records.</p></div>';
    }
  }

  document.addEventListener('DOMContentLoaded', async function () {
    if (!document.getElementById('dashboardContent')) return;
    try {
      var response = await SM.api('/api/student/dashboard');
      renderDashboard(response.data);
      SM.hide('dashboardLoading'); SM.show('dashboardContent');
    } catch (error) {
      SM.hide('dashboardLoading');
      SM.alert('dashboardAlert', SM.errorText(error), 'danger');
    }
    var button = document.getElementById('btnGenerateRecommendations');
    if (button) button.addEventListener('click', async function () {
      SM.setBusy(button, true);
      try {
        var result = await SM.api('/api/recommendations/generate', { method: 'POST', body: {} });
        SM.toast('Generated ' + result.data.generated + ' recommendations (' + result.data.method + ')', 'success');
        var refresh = await SM.api('/api/student/dashboard');
        renderDashboard(refresh.data);
      } catch (error) { SM.toast(SM.errorText(error), 'error'); }
      finally { SM.setBusy(button, false, 'Refresh my matches'); }
    });
  });
})();
