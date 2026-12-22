// Continue the object-fog test fixture after initialization. The 16px viewport keeps
// fill cost low. Time submission only, then drain the queue before the next batch.
    auto module = LoadLibraryA("bin\\Common.dll");
    R(module != nullptr, "test policy");
    auto policy = reinterpret_cast<void (__cdecl*)(bool)>(GetProcAddress(module, "SetTestPreferences"));
    R(policy != nullptr, "test policy export");
    policy(false);
    D3DADAPTER_IDENTIFIER9 adapter = {};
    C(a->GetAdapterIdentifier(0, 0, &adapter));
    printf("Adapter %s\n", adapter.Description);
    tss(1, D3DTSS_COLOROP, D3DTOP_MODULATE2X);
    tss(1, D3DTSS_COLORARG1, D3DTA_TEXTURE);
    tss(1, D3DTSS_COLORARG2, D3DTA_CURRENT);
    tss(1, D3DTSS_TEXCOORDINDEX, D3DTSS_TCI_CAMERASPACEREFLECTIONVECTOR);
    tss(1, D3DTSS_TEXTURETRANSFORMFLAGS, D3DTTFF_COUNT2);
    p->DeviceStates_.TextureBindings[1] = {&base,1,{}};
    C(d->SetTexture(1, base.Texture));
    D3DVIEWPORT9 viewport = {442,292,16,16,0,1};
    C(d->SetViewport(&viewport));
    IDirect3DVertexBuffer9* vb = nullptr;
    constexpr int parts = 8;
    C(d->CreateVertexBuffer(parts * sizeof(q), D3DUSAGE_WRITEONLY, fvf, D3DPOOL_MANAGED, &vb, nullptr));
    void* data = nullptr;
    C(vb->Lock(0, 0, &data, 0));
    for (int part = 0; part < parts; ++part)
    {
        for (int i = 0; i < 4; ++i)
        {
            V vertex = q[i];
            vertex.x = (vertex.x + 1.f + 2.f*part) / parts - 1.f;
            static_cast<V*>(data)[4*part+i] = vertex;
        }
    }
    C(vb->Unlock());
    C(d->SetStreamSource(0, vb, 0, sizeof(V)));
    e->SceneDepth.Width = 900;
    e->SceneDepth.Height = 600;
    FRPExRenderTargetDesc desc = {900,600,0,RPExFormatG16R16F};
    FRPExTexture* mask = nullptr;
    C(p->CreateExRenderTarget(&desc, &mask));

    struct Case { const char* name; unsigned flags; bool target, fast; bool grouped=false, cache=false; };
    const Case cases[] = {
        {"native", 256, true, false},
        {"ship", 2 | 512, true, false},
        {"solar_no_target", 512 | 2048, false, false},
        {"solar", 512 | 2048, true, false},
        {"ship_fast_policy", 2 | 512, true, true},
        {"solar_fast_policy", 512 | 2048, true, true},
        {"ship_grouped", 2 | 512, true, false, true},
        {"solar_grouped", 512 | 2048, true, false, true},
        {"ship_cache", 2 | 512, true, false, false, true},
        {"solar_cache", 512 | 2048, true, false, false, true}
    };
    constexpr int batch = 512;
    constexpr int count = sizeof(cases) / sizeof(cases[0]);
    DWORD colors[count][16][16] = {};
    IDirect3DSurface9* maskRead = nullptr;
    C(d->CreateOffscreenPlainSurface(900,600,D3DFMT_G16R16F,D3DPOOL_SYSTEMMEM,&maskRead,nullptr));
    DWORD coverage[count][16][16] = {};
    auto readPixels = [&](IDirect3DSurface9* surface, IDirect3DSurface9* dest, DWORD pixels[16][16])
    {
        C(d->GetRenderTargetData(surface,dest));
        RECT area = {442,292,458,308};
        C(dest->LockRect(&lock, &area, D3DLOCK_READONLY));
        for (int y = 0; y < 16; ++y)
            memcpy(pixels[y], static_cast<char*>(lock.pBits)+y*lock.Pitch, sizeof(pixels[y]));
        C(dest->UnlockRect());
    };
    FILE* out = fopen(argv[1], "w");
    R(out != nullptr, "samples file");
    fprintf(out, "round,case,calls,cpu_us_per_call,writes,color\n");
    for (int round = -3; round < 31; ++round)
    {
        for (int step = 0; step < count; ++step)
        {
            int index = (round + count + step) % count;
            const auto& test = cases[index];
            policy(test.fast);
            Rp9DeviceCalls().Enabled = test.cache;
            Rp9DeviceCalls().Invalidate();
            p->ExSurfaceRelease();
            C(p->SetObjectFadeTarget(test.target ? mask : nullptr));
            C(p->SetLocalShadowReceiver(test.flags));
            C(d->ColorFill(mask->Surface, nullptr, 0));
            C(d->Clear(0, nullptr, D3DCLEAR_TARGET, 0xff000000, 1, 0));
            C(d->BeginScene());
            const bool enhanced = test.flags != 256;
            const bool composite = test.target && (test.flags & 2048);
            const bool active = p->ExSurfaceBegin();
            R(active == enhanced, test.name);
            R(e->bObjectFadeBound == composite, "mask routing");
            if (active) p->ExSurfaceEnd();
            Rp9DeviceCalls().ResetCounters();
            auto start = std::chrono::steady_clock::now();
            for (int i = 0; i < batch/parts; ++i)
            {
                id._41 = (i % 8) * .001f;
                C(d->SetTransform(D3DTS_WORLD, &id));
                p->Transforms_.World.Values[12] = id._41;
                for (int part = 0; part < parts; ++part)
                {
                    if (!test.grouped || part == 0) R(p->ExSurfaceBegin() == enhanced, test.name);
                    C(d->DrawPrimitive(D3DPT_TRIANGLESTRIP, 4*part, 2));
                    if (enhanced && (!test.grouped || part == parts-1)) p->ExSurfaceEnd();
                }
            }
            double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
            C(d->EndScene());
            R(!e->bObjectFadeBound, "mask left bound");
            DWORD frame[16][16], visibility[16][16];
            readPixels(target,read,frame);
            readPixels(mask->Surface,maskRead,visibility);
            DWORD pixel = frame[8][9];
            for (int x = 1; x < 16; x += 2)
                R((frame[8][x] & 0x00ffffff) != 0, "empty strip");
            if (round == -3)
            {
                memcpy(colors[index],frame,sizeof(frame));
                memcpy(coverage[index],visibility,sizeof(visibility));
            }
            R(!memcmp(frame,colors[index],sizeof(frame)), "unstable frame");
            R(!memcmp(visibility,coverage[index],sizeof(visibility)), "unstable coverage");
            if (round >= 0)
                fprintf(out, "%d,%s,%d,%.6f,%llu,%08lx\n", round, test.name, batch, us/batch, Rp9DeviceCalls().Submitted, pixel);
        }
    }
    fclose(out);
    FILE* pixels = fopen("pixels.bin", "wb");
    R(pixels != nullptr, "reference pixels");
    fwrite(colors, 1, sizeof(colors), pixels);
    fwrite(coverage, 1, sizeof(coverage), pixels);
    fclose(pixels);
    R(memcmp(coverage[1],coverage[3],sizeof(coverage[1])) != 0, "missing solar visibility");
    for (int i = 4; i < count; ++i)
    {
        int ref = i % 2 ? 3 : 1;
        R(!memcmp(colors[i],colors[ref],sizeof(colors[i])), "changed color");
        R(!memcmp(coverage[i],coverage[ref],sizeof(coverage[i])), "changed coverage");
    }
    puts("PASS material routing, viewport colors and fog mask");
    // Interleave material draws with writes by another pass. Both an explicit
    // RP9 write and an untracked state block restore must invalidate reuse.
    Rp9DeviceCalls().Enabled = false;
    C(p->SetObjectFadeTarget(mask));
    C(p->SetLocalShadowReceiver(512 | 2048));
    C(d->BeginScene());
    R(p->ExSurfaceBegin(), "reference surface");
    float vs[17*4], ps[52*4], nextVs[17*4], nextPs[52*4];
    C(d->GetVertexShaderConstantF(0,vs,17));
    C(d->GetPixelShaderConstantF(0,ps,52));
    p->ExSurfaceEnd();
    float other[] = {-4,-3,-2,-1};
    for (int pass = 0; pass < 2; ++pass)
    {
        if (!pass)
        {
            C(Rp9SetVertexConstants(d,15,other,1));
            C(Rp9SetPixelConstants(d,27,other,1));
            C(Rp9SetRenderState(d,D3DRS_COLORWRITEENABLE1,0));
        }
        else
        {
            C(d->SetVertexShaderConstantF(0,other,1));
            C(d->SetPixelShaderConstantF(0,other,1));
            C(d->SetRenderState(D3DRS_COLORWRITEENABLE1,0));
            Rp9DeviceCalls().Invalidate();
        }
        R(p->ExSurfaceBegin(), "resume surface");
        DWORD writes;
        C(d->GetRenderState(D3DRS_COLORWRITEENABLE1,&writes));
        C(d->GetVertexShaderConstantF(0,nextVs,17));
        C(d->GetPixelShaderConstantF(0,nextPs,52));
        R(writes==15 && !memcmp(vs,nextVs,sizeof(vs)) && !memcmp(ps,nextPs,sizeof(ps)), "stale state");
        p->ExSurfaceEnd();
    }
    C(d->EndScene());
    puts("PASS foreign writes, invalidation and object mask rebind");
    return 0;
}
