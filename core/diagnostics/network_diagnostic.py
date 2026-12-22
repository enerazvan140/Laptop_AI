from core.models.issue import Issue


class NetworkDiagnostic:
    def analyze(self, snapshot):
        issues = []

        network = snapshot.network

        if not network or network.get("available", True) is False:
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
        # Lipsa conexiunii trebuie detectata inclusiv la prima esantionare.
        if not connected:
            issues.append(
                Issue(
                    code="NO_NETWORK",
                    title="Nicio interfață de rețea activă",
                    description="Nu a fost detectată o interfață de rețea activă.",
                    severity="critical"
                )
            )
            return issues

        if not network.get("traffic_sampled", True):
            return issues

        sent = network.get("sent_delta", network.get("sent", 0))
        received = network.get("received_delta", network.get("received", 0))

        if sent == 0 and received == 0:
            issues.append(
                Issue(
                    code="NETWORK_IDLE",
                    title="Trafic de rețea inexistent",
                    description="Nu a fost detectată activitate de rețea.",
                    severity="info"
                )
            )

        return issues