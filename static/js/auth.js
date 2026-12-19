/* Login, registration, profile, education and account security forms. */
(function () {
  'use strict';
  if (!window.SM) return;

  function value(id) { var el = document.getElementById(id); return el ? el.value.trim() : ''; }
  function boolOrEmpty(v) { return v === 'true' ? true : (v === 'false' ? false : ''); }
  function numberOrEmpty(v) { return v === '' ? '' : Number(v); }

  document.addEventListener('DOMContentLoaded', async function () {
    var loginForm = document.getElementById('loginForm');
    if (loginForm) {
      loginForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        SM.clearAlert('authAlert');
        SM.applyErrors(loginForm, []);
        var button = document.getElementById('loginSubmit');
        SM.setBusy(button, true);
        try {
          await SM.api('/api/auth/login', {
            method: 'POST',
            body: { email: value('email'), password: value('password'), remember: document.getElementById('remember').checked }
          });
          await SM.refreshCsrf();
          SM.toast('Logged in successfully', 'success');
          window.location.href = '/dashboard';
        } catch (error) {
          SM.errorText(error).split('. ').forEach(function (message) { SM.toast(message, 'error'); });
          SM.applyErrors(loginForm, error.errors);
          SM.setBusy(button, false, 'Log in');
        }
      });
    }

    var registerForm = document.getElementById('registerForm');
    if (registerForm) {
      registerForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        SM.clearAlert('authAlert');
        SM.applyErrors(registerForm, []);
        if (value('password') !== value('confirm_password')) {
          SM.applyErrors(registerForm, ['confirm_password does not match password']);
          SM.toast('Passwords do not match', 'error');
          return;
        }
        var button = document.getElementById('registerSubmit');
        SM.setBusy(button, true);
        try {
          await SM.api('/api/auth/register', {
            method: 'POST',
            body: { full_name: value('full_name'), email: value('email'), password: value('password') }
          });
          SM.alert('authAlert', 'Account created. You can log in now.', 'success');
          SM.toast('Registration successful', 'success');
          setTimeout(function () { window.location.href = '/login'; }, 1200);
        } catch (error) {
          SM.errorText(error).split('. ').forEach(function (message) { SM.toast(message, 'error'); });
          SM.applyErrors(registerForm, error.errors);
          SM.setBusy(button, false, 'Create account');
        }
      });
    }

    var profileForm = document.getElementById('profileForm');
    if (profileForm) {
      try {
        var me = await SM.api('/api/auth/me');
        var response = await SM.api('/api/student/profile');
        var student = response.data.student || {};
        document.getElementById('email').value = response.data.user.email || me.data.email;
        document.getElementById('full_name').value = response.data.user.full_name || '';
        ['date_of_birth', 'gender', 'phone_number', 'state', 'district', 'community_category'].forEach(function (field) {
          if (document.getElementById(field)) document.getElementById(field).value = student[field] || '';
        });
        document.getElementById('annual_family_income').value = student.annual_family_income == null ? '' : student.annual_family_income;
        document.getElementById('first_graduate_status').value = student.first_graduate_status == null ? '' : String(student.first_graduate_status);
        document.getElementById('disability_status').value = student.disability_status == null ? '' : String(student.disability_status);
        document.getElementById('verificationStatus').textContent = me.data.email_verified
          ? 'Your email address is verified.' : 'Your email address is not verified yet.';
      } catch (error) { SM.alert('profileAlert', SM.errorText(error), 'danger'); }

      profileForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        SM.clearAlert('profileAlert');
        SM.applyErrors(profileForm, []);
        var button = document.getElementById('profileSubmit');
        SM.setBusy(button, true);
        try {
          await SM.api('/api/student/profile', {
            method: 'PUT',
            body: {
              full_name: value('full_name'),
              date_of_birth: value('date_of_birth'),
              gender: value('gender'),
              phone_number: value('phone_number'),
              state: value('state'),
              district: value('district'),
              community_category: value('community_category'),
              annual_family_income: numberOrEmpty(value('annual_family_income')),
              first_graduate_status: boolOrEmpty(value('first_graduate_status')),
              disability_status: boolOrEmpty(value('disability_status'))
            }
          });
          SM.alert('profileAlert', 'Profile saved to the database.', 'success');
          SM.toast('Profile saved', 'success');
        } catch (error) {
          SM.applyErrors(profileForm, error.errors);
          SM.alert('profileAlert', SM.errorText(error), 'danger');
        } finally { SM.setBusy(button, false, 'Save profile'); }
      });

      var passwordForm = document.getElementById('passwordForm');
      passwordForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        var button = document.getElementById('passwordSubmit');
        SM.setBusy(button, true);
        try {
          await SM.api('/api/auth/change-password', {
            method: 'POST', body: { current_password: value('current_password'), new_password: value('new_password') }
          });
          passwordForm.reset();
          SM.toast('Password changed successfully', 'success');
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        finally { SM.setBusy(button, false, 'Change password'); }
      });

      document.getElementById('resendVerification').addEventListener('click', async function () {
        try {
          var result = await SM.api('/api/auth/resend-verification', { method: 'POST', body: {} });
          SM.toast(result.message, 'success');
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
      });
    }

    var educationForm = document.getElementById('educationForm');
    if (educationForm) {
      try {
        var ed = await SM.api('/api/student/education');
        Object.keys(ed.data).forEach(function (field) {
          var el = document.getElementById(field);
          if (el && ed.data[field] != null) el.value = ed.data[field];
        });
      } catch (error) { SM.alert('educationAlert', SM.errorText(error), 'danger'); }

      async function saveEducation() {
        var button = document.getElementById('educationSubmit');
        SM.setBusy(button, true);
        try {
          await SM.api('/api/student/education', {
            method: 'PUT',
            body: {
              education_level: value('education_level'), course_name: value('course_name'),
              institution_name: value('institution_name'), university: value('university'),
              current_year: numberOrEmpty(value('current_year')), previous_qualification: value('previous_qualification'),
              percentage: numberOrEmpty(value('percentage')), cgpa: numberOrEmpty(value('cgpa')),
              academic_year: value('academic_year')
            }
          });
          SM.alert('educationAlert', 'Education details saved to the database.', 'success');
          SM.toast('Education details saved', 'success');
          return true;
        } catch (error) {
          SM.applyErrors(educationForm, error.errors);
          SM.alert('educationAlert', SM.errorText(error), 'danger');
          return false;
        } finally { SM.setBusy(button, false, 'Save education details'); }
      }

      educationForm.addEventListener('submit', async function (event) {
        event.preventDefault(); SM.clearAlert('educationAlert'); await saveEducation();
      });
      document.getElementById('generateAfterEducation').addEventListener('click', async function () {
        if (await saveEducation()) {
          try {
            var result = await SM.api('/api/recommendations/generate', { method: 'POST', body: {} });
            SM.toast('Generated ' + result.data.generated + ' recommendations', 'success');
            window.location.href = '/recommendations';
          } catch (error) { SM.toast(SM.errorText(error), 'error'); }
        }
      });
    }

    var verifyBtn = document.getElementById('verifyBtn');
    if (verifyBtn) {
      verifyBtn.addEventListener('click', async function () {
        try {
          await SM.api('/api/auth/verify-email', { method: 'POST', body: { token: verifyBtn.dataset.token } });
          document.getElementById('verifyMessage').textContent = 'Email verified. You can now use your account.';
          SM.toast('Email verified', 'success');
        } catch (error) { SM.toast(SM.errorText(error), 'error'); }
      });
      document.getElementById('resendBtn').addEventListener('click', async function () {
        try { var result = await SM.api('/api/auth/resend-verification', { method: 'POST', body: {} }); SM.toast(result.message, 'success'); }
        catch (error) { SM.toast(SM.errorText(error), 'error'); }
      });
    }
  });
})();
