# Campus / Enterprise Wi-Fi in the Network popup

`Campus Connecte` (and most university Wi-Fi) is **WPA2-Enterprise (802.1X)**.
It is *not* the same as normal WPA2: instead of only a password, it also needs an
**identity (username/student ID)** and a specific **EAP method**.

The popup now detects this automatically.

## How to use the UI

1. Open the network popup and go to the **Wi-Fi** tab.
2. Click `Campus Connecte`.
3. Because the network is `WPA2 802.1X`, the popup shows three rows:
   - **Identity / Username** — your student ID (or `ID@domain`)
   - **Password** — your password (hidden)
   - **Method pill** — shows the EAP method; **click it to cycle** through methods
4. Type identity, press **Enter** (focus moves to password), type password,
   press **Enter** to connect.
5. Press **Esc** to cancel.

When it connects once, NetworkManager saves the profile (`autoconnect yes`), so
next time it joins by itself.

## EAP methods available in the pill

| Pill label              | nmcli EAP | phase2        | Typical campus      |
|-------------------------|-----------|---------------|---------------------|
| `PEAP · MSCHAPv2`       | peap      | mschapv2      | **try this first**  |
| `TTLS · PAP`            | ttls      | pap           | eduroam-style       |
| `TTLS · MSCHAPv2`       | ttls      | mschapv2      |                     |
| `TTLS · EAP-MSCHAP`     | ttls      | eap+mschapv2  |                     |
| `PEAP · GTC`            | peap      | gtc           |                     |

If the default fails, reopen the prompt, click the pill to pick the next method,
and try again.

## What the popup runs under the hood

For an enterprise network it creates a real NetworkManager profile instead of a
one-shot connect:

```bash
nmcli connection delete 'Campus Connecte' 2>/dev/null
nmcli connection add type wifi con-name 'Campus Connecte' ssid 'Campus Connecte' \
  connection.autoconnect yes wifi-sec.key-mgmt wpa-eap \
  802-1x.eap peap 802-1x.phase2-auth mschapv2 802-1x.phase1-peapver 0 \
  802-1x.identity 'YOUR_ID' 802-1x.password 'YOUR_PASSWORD'
nmcli connection up 'Campus Connecte'
```

On failure the profile is deleted automatically (same as before), so a wrong
password never leaves a broken profile behind.

## Command-line equivalent

A standalone helper with the same methods lives at `~/campus-wifi/campus-wifi.sh`
(see `~/campus-wifi/README.md`):

```bash
~/campus-wifi/campus-wifi.sh -i YOUR_ID              # PEAP/MSCHAPv2, prompts password
~/campus-wifi/campus-wifi.sh --try-all -i YOUR_ID    # try every method
```

## Files changed for this feature

- `network/NetworkPopup.qml`
  - `pendingWifiSecurity` / `pendingIsEnterprise` / `eapMethods` state
  - `connectEnterprise()` builds and activates the 802.1X profile
  - password layer now has an identity field + method pill for enterprise nets
