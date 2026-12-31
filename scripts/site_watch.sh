#!/bin/bash
# Every day: do all the sites answer, and is the padlock certificate visitors see good for at least 10 more days?
# (Oliver, 31 Dec 2026: "We can't let that happen.") A failed run makes GitHub email the owner.
bad=0
for h in stayodds.com www.stayodds.com boards.stayodds.com uncharteditinerary.com gazedice.com techinthecar.com; do
  case $h in boards.*) u=https://$h/OSL;; *) u=https://$h/;; esac
  code=$(curl -sL -A "StayOdds-watch/1.0" --retry 3 --retry-delay 10 --retry-all-errors -m 30 -o /dev/null -w '%{http_code}' "$u")
  end=$(echo | openssl s_client -connect $h:443 -servername $h 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
  days=$(python3 -c "import sys,datetime as d;print((d.datetime.strptime(sys.argv[1],'%b %d %H:%M:%S %Y GMT')-d.datetime.utcnow()).days)" "$end" 2>/dev/null || echo -1)
  echo "$h: answers $code, certificate good for $days more days"
  if [ "$code" != 200 ] || [ "$days" -lt 10 ]; then echo "::error::$h needs a look: answers $code, certificate $days days"; bad=1; fi
done
# StayOdds sits behind Cloudflare. GitHub must keep answering it even if GitHub's own certificate for it has run out.
o=$(curl -sk -m 30 -o /dev/null -w '%{http_code}' --resolve nocert-test.example.org:443:185.199.108.153 -H 'Host: stayodds.com' https://nocert-test.example.org/)
echo "stayodds.com straight from GitHub, no certificate: $o"; [ "$o" = 200 ] || { echo "::error::GitHub no longer answers stayodds.com without its certificate"; bad=1; }
exit $bad
