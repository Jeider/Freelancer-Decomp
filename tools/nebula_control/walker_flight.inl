    // Replay the flight at the original 1360x768. The scene depth is synthetic.
    FILE* frames = fopen(argv[1], "rb");
    FILE* output = fopen(argv[4], "wb");
    Require(frames && output, "flight files");
    // Optional timestamps for the sky pass plus composite, without readback or PNG I/O.
    const bool timeSky = std::getenv("FL_NEBULA_TIMING") != nullptr;
    // Live camera constants already contain the remapped coverage threshold and slope.
    const bool captured = std::getenv("FL_NEBULA_CAPTURED_CONSTANTS") != nullptr;
    // Optional edge test. Frames 1 and 2 give the unobstructed sky and a
    // full plane. Slide the cut between those exact depths one pixel per frame.
    const bool silhouette = std::getenv("FL_NEBULA_SILHOUETTE") != nullptr;
    IDirect3DQuery9 *begin = nullptr, *end = nullptr, *freq = nullptr, *disjoint = nullptr;
    if (timeSky) {
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP, &begin));
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP, &end));
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ, &freq));
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT, &disjoint));
    }
    // Optional native puff atlas, sampled with the same clamp state as the client.
    IDirect3DTexture9* puffAtlas = nullptr;
    if (const char* path = std::getenv("FL_NEBULA_PUFF_ATLAS")) {
        Check(D3DXCreateTextureFromFileExA(d, path, D3DX_DEFAULT, D3DX_DEFAULT, D3DX_FROM_FILE,
            0, D3DFMT_UNKNOWN, D3DPOOL_MANAGED, D3DX_FILTER_NONE, D3DX_FILTER_NONE, 0,
            nullptr, nullptr, &puffAtlas));
        Check(d->SetSamplerState(2, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP));
        Check(d->SetSamplerState(2, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP));
        Check(d->SetSamplerState(2, D3DSAMP_MINFILTER, D3DTEXF_LINEAR));
        Check(d->SetSamplerState(2, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR));
        Check(d->SetSamplerState(2, D3DSAMP_MIPFILTER, D3DTEXF_LINEAR));
        Check(d->SetTexture(2, puffAtlas));
    }
    float z;
    while (fread(c, sizeof(c), 1, frames)) {
        Require(fread(p, sizeof(p), 1, frames) && fread(&z, sizeof(z), 1, frames), "frame");
        const float coverage = c[16][0], softness = c[16][1];
        int hi = -1;
        double above = 0;
        for (int b = 255; !captured && b >= 0; --b) {
            above += hist[b];
            if (hi < 0 && above >= coverage * (1. - softness) * noise.size()) hi = b;
            if (above >= coverage * noise.size()) {
                c[16][0] = b / 255.f;
                c[16][1] = 255.f / (std::max)(1, hi - b);
                c[91][3] = (b + hi) / 510.f;
                break;
            }
        }
        if (silhouette && z <= -2) {
            D3DLOCKED_RECT lock;
            Check(depth->LockRect(0, &lock, nullptr, 0));
            const float plane = c[0][0] + c[0][1] / 1500.f;
            for (unsigned y = 0; y < H; ++y) {
                float* row = (float*)((char*)lock.pBits + y * lock.Pitch);
                const int edge = int(W / 2 + y / 3) - int(H / 6) + int(-z) - 3;
                for (unsigned x = 0; x < W; ++x)
                    row[x] = z == -2 || int(x) < edge ? plane : 1.f;
            }
            Check(depth->UnlockRect(0));
            Check(d->SetTexture(0, depth));
        } else {
            if (z > 0) setDepth(z, false);
            Check(d->SetTexture(0, z > 0 ? depth : sky));
        }
        if (timeSky && z < 0) {
            std::vector<double> times;
            for (int i = 0; i < 32; ++i) {
                Check(d->BeginScene());
                Check(disjoint->Issue(D3DISSUE_BEGIN));
                Check(begin->Issue(D3DISSUE_END));
                pass(true);
                pass(false);
                Check(end->Issue(D3DISSUE_END));
                Check(disjoint->Issue(D3DISSUE_END));
                Check(freq->Issue(D3DISSUE_END));
                Check(d->EndScene());
                UINT64 a, b, hz;
                BOOL bad;
                Query(end, &b, 8);
                Query(begin, &a, 8);
                Query(freq, &hz, 8);
                Query(disjoint, &bad, 4);
                if (i >= 8 && !bad && hz && b > a)
                    times.push_back(double(b - a) * 1000 / hz);
            }
            Require(times.size() >= 12, "valid GPU timestamps");
            std::sort(times.begin(), times.end());
            printf("view %d sky_ms %.4f\n", int(-z), times[times.size()/2]);
            Check(d->SetTexture(1, nullptr));
        }
        Check(d->BeginScene());
        pass(true);
        Check(d->EndScene());
        auto pixels = rawVolume();
        Require(fwrite(pixels.data(), 1, pixels.size(), output) == pixels.size(), "volume samples");
        // The first cruise view, then the two clear pockets. Use the actual
        // composite and colour mapping over a dark sky without lighting sprites.
        if (z < 0) {
            Check(d->SetRenderTarget(0, back));
            Check(d->Clear(0, nullptr, D3DCLEAR_TARGET, 0xff03020b, 1, 0));
            Check(d->BeginScene());
            pass(false);
            Check(d->EndScene());
            char fileName[MAX_PATH];
            sprintf_s(fileName, "%s_%d.png", argv[4], int(-z));
            Check(D3DXSaveSurfaceToFileA(fileName, D3DXIFF_PNG, back, nullptr, nullptr));
            Check(d->SetTexture(1, nullptr));
        }
    }
    if (timeSky) {
        begin->Release();
        end->Release();
        freq->Release();
        disjoint->Release();
    }
    if (puffAtlas) {
        Check(d->SetTexture(2, nullptr));
        puffAtlas->Release();
    }
    fclose(frames);
    fclose(output);
    return 0;
}
