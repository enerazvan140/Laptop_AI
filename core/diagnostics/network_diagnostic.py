from core.models.issue import Issue


class NetworkDiagnostic:
    def analyze(self, snapshot):
        issues = []

        network = snapshot.network

        if not network:
            issues.append(
                Issue(
                    code="NETWORK_UNKNOWN",
                    title="Informații de rețea indisponibile",
                    description="Nu au putut fi obținute date despre conexiunea de rețea.",
                    severity="warning"
                )
            )
            return issues

        connected = network.get("connected", False)
        sent = network.get("sent", 0)
        received = network.get("received", 0)

        if not connected:
            issues.append(
                Issue(
                    code="NO_NETWORK",
                    title="Fără conexiune la internet",
                    description="Sistemul nu pare conectat la o rețea.",
                    severity="critical"
                )
            )

        elif sent == 0 and received == 0:
            issues.append(
                Issue(
                    code="NETWORK_IDLE",
                    title="Trafic de rețea inexistent",
                    description="Nu a fost detectată activitate de rețea.",
                    severity="info"
                )
            )

        return issues