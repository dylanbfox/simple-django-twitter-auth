from django.shortcuts import render, redirect
from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden
try:
	from django.urls import reverse
except ImportError:
	from django.core.urlresolvers import reverse
try:
	from django.utils.http import url_has_allowed_host_and_scheme
	def _is_safe_url(url, host):
		return url_has_allowed_host_and_scheme(url, allowed_hosts={host})
except ImportError:
	from django.utils.http import is_safe_url as _is_safe_url
from django.contrib.auth import login as django_login

from twython import Twython

from django_twitter_auth.models import TwitterProfile

def _safe_redir_to(request):
	redir_to = request.GET.get('redir_to', '')
	if redir_to and _is_safe_url(redir_to, request.get_host()):
		return redir_to
	return ''

def login(request):
	if request.GET.get('denied'):
		return redirect(_safe_redir_to(request) or '/')

	if request.GET.get('oauth_verifier'):
		temp_token = request.session.get('oauth_token')
		twitter_token = request.GET.get('oauth_token')
		if not temp_token or temp_token != twitter_token:
			return HttpResponseForbidden()
		oauth_verifier = request.GET['oauth_verifier']
		twitter = Twython(
			settings.TWITTER_APP_KEY,
			settings.TWITTER_APP_SECRET,
			request.session['oauth_token'],
			request.session['oauth_token_secret']
		)
		final_auth = twitter.get_authorized_tokens(oauth_verifier)

		profile, new = TwitterProfile.objects.get_or_create(
			OAUTH_TOKEN=final_auth['oauth_token'], # final token
			OAUTH_TOKEN_SECRET=final_auth['oauth_token_secret'], # final token
		)

		# if we updated the tokens, must refresh the instance
		try:
			profile.user
		except Exception:
			profile = TwitterProfile.objects.get(OAUTH_TOKEN=final_auth['oauth_token'])
			new = False

		profile.user.backend = 'django.contrib.auth.backends.ModelBackend'
		django_login(request, profile.user)		

		redir_to = _safe_redir_to(request)
		if new and getattr(settings, 'TWITTER_NEW_USER_URL', False):
			return redirect(
				settings.TWITTER_NEW_USER_URL +
				"?redir_to=" + redir_to
			)
		else:
			return redirect(redir_to or '/')

	twitter = Twython(
		settings.TWITTER_APP_KEY,
		settings.TWITTER_APP_SECRET,
	)

	callback_url = (
		settings.HOST + 
		reverse('django_twitter_auth:login') + 
		"?redir_to=" + request.META.get('HTTP_REFERER', '')
	)
	auth = twitter.get_authentication_tokens(
		callback_url=callback_url
	)
	request.session['oauth_token'] = auth['oauth_token']
	request.session['oauth_token_secret'] = auth['oauth_token_secret']
	return redirect(auth['auth_url'])