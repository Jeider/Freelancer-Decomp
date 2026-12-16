    // Keep the original detail texture on s1. Coverage and s3 use the same
    // tetrahedral field as the client, including its narrower histogram.
    std::vector<unsigned long> ice;
    NebulaFacetedNoise::Generate(noise, &ice);
    noise.swap(ice);
    memset(hist, 0, sizeof(hist));
    for (auto pixel : noise) ++hist[(pixel >> 16) & 255];
    const unsigned size = NebulaFacetedNoise::Size;
    IDirect3DVolumeTexture9* facets = nullptr;
    Check(d->CreateVolumeTexture(size, size, size, 1, 0, D3DFMT_A8R8G8B8,
                                 D3DPOOL_MANAGED, &facets, nullptr));
    Check(facets->LockBox(0, &box, nullptr, 0));
    for (unsigned z = 0; z < size; ++z)
        for (unsigned y = 0; y < size; ++y)
            memcpy((char*)box.pBits + z * box.SlicePitch + y * box.RowPitch,
                   &noise[(z * size + y) * size], size * sizeof(DWORD));
    Check(facets->UnlockBox(0));
    Check(d->SetSamplerState(3, D3DSAMP_MINFILTER, D3DTEXF_LINEAR));
    Check(d->SetSamplerState(3, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR));
    for (auto address : {D3DSAMP_ADDRESSU, D3DSAMP_ADDRESSV, D3DSAMP_ADDRESSW})
        Check(d->SetSamplerState(3, address, D3DTADDRESS_WRAP));
    Check(d->SetTexture(3, facets));
    facets->Release();
