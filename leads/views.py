from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import escape
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import PublicEndpointAuthentication
from accounts.permissions import PublicEndpointPermission
from leads.models import Lead
from leads.serializers import LeadSerializer
from leads.throttles import LeadThrottle

logger = logging.getLogger(__name__)

THANKS = {"detail": "Thanks. We'll be in touch within 24 hours."}


def _notify_team(lead: Lead) -> bool:
    """Email the lead to our team. Returns whether it went out; a failure never loses the lead."""
    received = timezone.localtime(lead.created_at).strftime("%d %b %Y, %I:%M %p")
    organisation = lead.organisation or "Not given"
    text = (
        "Hi team,\n\n"
        "Someone has asked for a Slot demo through the website.\n\n"
        f"Name: {lead.name}\n"
        f"Hospital / clinic: {organisation}\n"
        f"Email: {lead.email}\n"
        f"Phone: {lead.phone}\n"
        f"Received: {received}\n\n"
        "We promise a reply within 24 hours, with a Google Meet invite and a sample Slot call in "
        "their language. Reply to this email to write to them directly.\n"
    )
    phone_href = "".join(ch for ch in lead.phone if ch.isdigit() or ch == "+")
    rows = [
        ("Name", escape(lead.name)),
        ("Hospital / clinic", escape(organisation)),
        ("Email", f'<a href="mailto:{escape(lead.email)}" style="color:#00796b;">{escape(lead.email)}</a>'),
        ("Phone", f'<a href="tel:{escape(phone_href)}" style="color:#00796b;">{escape(lead.phone)}</a>'),
        ("Received", escape(received)),
    ]
    row_html = "".join(
        f'<tr><td style="padding:10px 0;border-bottom:1px solid #e5eaf0;color:#64748b;width:150px;">{label}</td>'
        f'<td style="padding:10px 0;border-bottom:1px solid #e5eaf0;color:#0b1f3a;font-weight:600;">{value}</td></tr>'
        for label, value in rows
    )
    html = (
        '<div style="background:#eef2f6;padding:24px 12px;font-family:Arial,Helvetica,sans-serif;font-size:15px;">'
        '<table role="presentation" cellpadding="0" cellspacing="0" width="100%" '
        'style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #dde4ec;border-radius:12px;">'
        '<tr><td style="background:#0b1f3a;border-radius:12px 12px 0 0;padding:20px 28px;color:#ffffff;'
        'font-size:18px;font-weight:600;">New demo request</td></tr>'
        '<tr><td style="padding:24px 28px;color:#334155;line-height:1.6;">'
        '<p style="margin:0 0 16px;">Hi team,</p>'
        '<p style="margin:0 0 16px;">Someone has asked for a Slot demo through the website.</p>'
        f'<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="font-size:15px;">{row_html}</table>'
        '<p style="margin:20px 0 0;">We promise a reply within 24 hours, with a Google Meet invite and a sample '
        'Slot call in their language. Reply to this email to write to them directly.</p>'
        '</td></tr></table></div>'
    )
    try:
        message = EmailMultiAlternatives(
            subject=f"New Slot enquiry: {lead.organisation or lead.name}",
            body=text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[settings.LEAD_NOTIFY_EMAIL],
            cc=settings.LEAD_NOTIFY_CC,
            reply_to=[lead.email],
        )
        message.attach_alternative(html, "text/html")
        message.send()
    except Exception:
        logger.exception("Could not email the lead notification for lead %s", lead.pk)
        return False
    return True


class LeadCreateView(APIView):
    """Public: the "Talk to us" form on the Slot website."""

    authentication_classes = [PublicEndpointAuthentication]
    permission_classes = [PublicEndpointPermission]
    throttle_classes = [LeadThrottle]

    def post(self, request):
        # A hidden field real visitors never fill in: bots do. Answer as if it worked, and save nothing.
        if str(request.data.get("website", "")).strip():
            return Response(THANKS, status=status.HTTP_201_CREATED)

        serializer = LeadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lead = Lead.objects.create(**serializer.validated_data)
        lead.notified = _notify_team(lead)
        lead.save(update_fields=["notified"])
        return Response(THANKS, status=status.HTTP_201_CREATED)
