#!/bin/bash

echo "post-create.sh"

git config --global --add safe.directory "${CONTAINER_WORKSPACE_FOLDER}"
