"""Recommendation emails, sent over SMTP."""

import logging
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from html import escape

from ..settings import get_settings

logger = logging.getLogger(__name__)

_SINGLE_ADDRESS = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+")


def send_email(to_email: str, subject: str, html_body: str) -> dict:
    """
    Send an HTML email via SMTP.

    Returns:
        {"success": True} on success
        {"success": False, "error": "..."} on failure. The error is safe to show.
    """
    settings = get_settings()
    if not settings.smtp_username or not settings.smtp_password:
        return {"success": False, "error": "SMTP credentials not configured in environment variables"}
    if not to_email:
        return {"success": False, "error": "Recipient email address is required"}
    # The address comes from the CV, so it may be anything, including a list.
    if not _SINGLE_ADDRESS.fullmatch(to_email):
        return {"success": False, "error": "The recipient email address is not valid"}

    message = EmailMessage()
    message["Subject"] = " ".join(subject.split())  # a line break would start a new header
    message["From"] = formataddr((settings.sender_name, settings.sender_email))
    message["To"] = to_email
    message.set_content(html_body, subtype="html")

    try:
        with smtplib.SMTP(
            settings.smtp_server, settings.smtp_port, timeout=settings.smtp_timeout_seconds
        ) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
    except smtplib.SMTPAuthenticationError:
        logger.error("The SMTP server rejected the configured login")
        return {"success": False, "error": "The mail server rejected the configured login"}
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Sending an email failed: %s", type(exc).__name__)
        return {"success": False, "error": "The email could not be sent"}

    return {"success": True}


def build_recommendation_email_html(
    candidate_name: str,
    overall_score: float,
    overall_grade: str,
    recommendations: list,
    summary_interpretation: str
) -> str:
    """
    Build an HTML email body with CV evaluation recommendations.

    Args:
        candidate_name: Name of the candidate
        overall_score: Overall CV score (0-100)
        overall_grade: Overall grade (EXCELLENT, GOOD, SATISFACTORY, WEAK)
        recommendations: List of recommendation strings
        summary_interpretation: Summary interpretation text

    Returns:
        HTML string for email body
    """
    candidate_name = escape(candidate_name)
    grade = escape((overall_grade or "N/A").upper())

    recommendations_section = ""
    if recommendations:
        recommendations_html = "<ol style='margin: 15px 0; padding-left: 25px;'>"
        for rec in recommendations:
            recommendations_html += f"<li style='margin-bottom: 10px; line-height: 1.5;'>{escape(rec)}</li>"
        recommendations_html += "</ol>"
        recommendations_section = (
            '<div class="section">'
            '<h2 class="section-title">💡 Recommendations for Improvement</h2>'
            f"{recommendations_html}"
            "</div>"
        )

    grade_color = {
        "EXCELLENT": "#00e5cc",
        "GOOD": "#10b981",
        "SATISFACTORY": "#f59e0b",
        "WEAK": "#ef4444"
    }.get(grade, "#00e5cc")

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            body {{
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                line-height: 1.6;
                color: #333;
                max-width: 600px;
                margin: 0 auto;
                padding: 20px;
                background-color: #f5f5f5;
            }}
            .container {{
                background-color: white;
                padding: 30px;
                border-radius: 8px;
                box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
            }}
            .header {{
                border-bottom: 3px solid {grade_color};
                padding-bottom: 15px;
                margin-bottom: 20px;
            }}
            .title {{
                font-size: 24px;
                font-weight: bold;
                color: #1f2937;
                margin: 0;
            }}
            .subtitle {{
                font-size: 14px;
                color: #6b7280;
                margin-top: 5px;
            }}
            .score-badge {{
                display: inline-block;
                background-color: {grade_color};
                color: white;
                padding: 10px 15px;
                border-radius: 6px;
                font-size: 16px;
                font-weight: bold;
                margin: 15px 0;
            }}
            .section {{
                margin: 25px 0;
                padding: 15px;
                background-color: #f9fafb;
                border-left: 4px solid {grade_color};
                border-radius: 4px;
            }}
            .section-title {{
                font-size: 16px;
                font-weight: bold;
                color: #1f2937;
                margin-top: 0;
                margin-bottom: 10px;
            }}
            .score-details {{
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 15px;
                margin: 15px 0;
            }}
            .score-item {{
                background: white;
                padding: 12px;
                border-radius: 4px;
                border: 1px solid #e5e7eb;
            }}
            .score-label {{
                font-size: 12px;
                font-weight: 600;
                text-transform: uppercase;
                color: #6b7280;
                margin-bottom: 5px;
            }}
            .score-value {{
                font-size: 18px;
                font-weight: bold;
                color: {grade_color};
            }}
            .footer {{
                margin-top: 30px;
                padding-top: 15px;
                border-top: 1px solid #e5e7eb;
                font-size: 13px;
                color: #6b7280;
                text-align: center;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1 class="title">CV Evaluation Recommendations</h1>
                <p class="subtitle">For: {candidate_name}</p>
            </div>

            <p>Dear {candidate_name},</p>

            <p>
                Thank you for submitting your CV for evaluation. We're pleased to share the results of your
                comprehensive CV assessment.
            </p>

            <div class="section">
                <h2 class="section-title">📊 Your Overall Assessment</h2>
                <div class="score-details">
                    <div class="score-item">
                        <div class="score-label">Overall Score</div>
                        <div class="score-value">{overall_score:.1f}/100</div>
                    </div>
                    <div class="score-item">
                        <div class="score-label">Overall Grade</div>
                        <div class="score-value">{grade}</div>
                    </div>
                </div>
            </div>

            {recommendations_section}

            <div class="section">
                <h2 class="section-title">📝 Assessment Summary</h2>
                <p>{escape(summary_interpretation)}</p>
            </div>

            <p>
                We believe these insights will help you strengthen your profile and demonstrate your achievements more
                effectively. If you have any questions about this assessment, please feel free to reach out.
            </p>

            <p>Best regards,<br><strong>TALASH Evaluation Team</strong></p>

            <div class="footer">
                <p>
                    This is an automated email from the TALASH CV Evaluation System.
                    Please do not reply directly to this email.
                </p>
            </div>
        </div>
    </body>
    </html>
    """
