#!/bin/sh
set -eu
if [ -z "${SIMZY_NON_LXP_SOURCE:-}" ]; then
  echo "Airbyte Community is not installed."
  echo "The only source is the LXP database, and the Python worker already reads it."
  echo "No Airbyte Cloud workspace was created."
  exit 1
fi
echo "A non-LXP source was named. Install Airbyte Community on this machine with its local installer."
echo "Stop if that installer asks for a credit card, a license key, or a cloud login."
echo "This script does not start an installer and does not create a cloud workspace."
exit 0
