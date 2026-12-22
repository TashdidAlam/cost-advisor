"""The fixed sentences for each kind of finding."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Sentences:
    title: str
    action: str
    check_first: str


SENTENCES = {
    "unattached_volume": Sentences(
        "Unattached disk",
        "Delete the disk.",
        "Do you still need the data? If so, take a snapshot first.",
    ),
    "old_volume_type": Sentences(
        "Disk with the old type gp2",
        "Change the type to gp3. The amount is the difference in price.",
        "Does the disk need more speed than gp3 includes?",
    ),
    "unused_address": Sentences(
        "Unused public IP address",
        "Release the address.",
        "Is the address written down in a DNS record or a firewall? You can't get it back.",
    ),
    "nat_gateway": Sentences(
        "NAT gateway",
        "Delete it. This project uses public subnets and gateway endpoints instead.",
        "Does a private subnet still send traffic through it?",
    ),
    "load_balancer_left_on": Sentences(
        "Load balancer left on",
        "Destroy the layer it belongs to, not only the load balancer.",
        "Is anybody working with it right now?",
    ),
    "logs_never_expire": Sentences(
        "Logs that never expire",
        "Set a retention time, for example 30 days.",
        "Do you have to keep these logs for longer?",
    ),
}
