#!/bin/bash
docker buildx build --platform linux/amd64 -t hektopaskal/recommendation_api:slim . --push


