FROM byob-mingw
RUN apt-get update && apt-get install -y --no-install-recommends nsis p7zip-full && rm -rf /var/lib/apt/lists/*
WORKDIR /out
