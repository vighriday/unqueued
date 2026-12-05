"""End-to-end local SMTP capture sink test for scripts/self_test.py."""

from __future__ import annotations

import socketserver
import threading
from pathlib import Path

import pytest
from backend.capture import ApprovalCaptureService
from backend.config import Settings
from backend.schemas import (
    CaptureRequest,
    ClaimClause,
    ClaimSummaryCounts,
    ConfirmedFacts,
    DraftReviewRequest,
)
from scripts.self_test import main as self_test_main


class _MiniSmtpHandler(socketserver.StreamRequestHandler):
    received_envelopes: list[dict[str, object]] = []

    def handle(self) -> None:
        self.wfile.write(b"220 localhost ESMTP MiniSink\r\n")
        mail_from = ""
        rcpt_to: list[str] = []
        data_lines: list[bytes] = []
        in_data = False
        while True:
            line = self.rfile.readline()
            if not line:
                break
            if in_data:
                if line == b".\r\n":
                    self.received_envelopes.append(
                        {"from": mail_from, "to": rcpt_to, "raw": b"".join(data_lines)}
                    )
                    self.wfile.write(b"250 OK\r\n")
                    in_data = False
                else:
                    data_lines.append(line)
                continue

            cmd = line.decode("utf-8", errors="replace").strip()
            upper = cmd.upper()
            if upper.startswith("EHLO") or upper.startswith("HELO"):
                self.wfile.write(b"250-localhost\r\n250 OK\r\n")
            elif upper.startswith("MAIL FROM:"):
                mail_from = cmd[10:].strip()
                self.wfile.write(b"250 OK\r\n")
            elif upper.startswith("RCPT TO:"):
                rcpt_to.append(cmd[8:].strip())
                self.wfile.write(b"250 OK\r\n")
            elif upper == "DATA":
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                in_data = True
            elif upper == "QUIT":
                self.wfile.write(b"221 Bye\r\n")
                break
            else:
                self.wfile.write(b"250 OK\r\n")


def test_self_test_cli_delivers_strictly_to_operator_mailbox_via_local_sink(
    isolated_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = ApprovalCaptureService(isolated_settings)
    rev_req = DraftReviewRequest(
        draftId="drf_smtp_1",
        revision=1,
        affiliationId="aff_bluecopa_satya_buddhavarapu",
        profileVersion=1,
        catalogRelease="rel_1",
        subject="FastAPI work for Bluecopa",
        body="Hi Satya,\n\nSharing my Python retrieval project.\n\nBest,\nAarav",
        generatedClaimMap=[
            ClaimClause(
                clauseId="cl_1",
                citation="[1]",
                text="Sharing my Python retrieval project.",
                status="source_supported",
            )
        ],
        confirmedUserClauses=[],
        confirmedFacts=ConfirmedFacts(skills=["Python"]),
    )
    approval = svc.issue_approval(
        rev_req,
        rev_req.generatedClaimMap,
        ClaimSummaryCounts(sourceSupported=1, userConfirmed=0, unresolved=0),
    )
    cap = svc.verify_and_capture(
        CaptureRequest(
            draftId=rev_req.draftId,
            revision=rev_req.revision,
            affiliationId=rev_req.affiliationId,
            profileVersion=rev_req.profileVersion,
            catalogRelease="rel_1",
            subject=rev_req.subject,
            body=rev_req.body,
            canonicalDigest=approval.canonicalDigest,
            approvalToken=approval.approvalToken,
        ),
        "rel_1",
    )
    eml_file = tmp_path / cap.emlFilename
    eml_file.write_bytes(cap.mime.encode("utf-8"))

    _MiniSmtpHandler.received_envelopes.clear()
    server = socketserver.TCPServer(("127.0.0.1", 0), _MiniSmtpHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        monkeypatch.setenv("UNQUEUED_SELFTEST_MAILBOX", "operator@example.com")
        monkeypatch.setenv("UNQUEUED_MAILPIT_HOST", "127.0.0.1")
        monkeypatch.setenv("UNQUEUED_MAILPIT_PORT", str(port))
        monkeypatch.setattr("builtins.input", lambda _: "y")

        rc = self_test_main(["--eml", str(eml_file), "--confirm-self-send", "--mailpit"])
        assert rc == 0
        assert len(_MiniSmtpHandler.received_envelopes) == 1
        env = _MiniSmtpHandler.received_envelopes[0]
        assert "operator@example.com" in str(env["from"])
        assert env["to"] == ["<operator@example.com>"]
        raw_text = bytes(env["raw"]).decode("utf-8")  # type: ignore[arg-type]
        assert "From: operator@example.com" in raw_text
        assert "To: operator@example.com" in raw_text
        assert "capture-sink@example.invalid" not in raw_text
    finally:
        server.shutdown()
        server.server_close()
