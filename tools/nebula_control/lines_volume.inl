    // Same 128^3 A8R8G8B8 payload, trilinear filtering and wrap as the client.
    std::vector<unsigned long> field(128*128*128);
    FILE* lines=fopen(argv[6],"rb");
    Require(lines && fseek(lines,16,SEEK_SET)==0,"Lines header");
    Require(fread(field.data(),4,field.size(),lines)==field.size(),"Lines density");
    fclose(lines);
    IDirect3DVolumeTexture9* density=nullptr;
    Check(d->CreateVolumeTexture(128,128,128,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&density,nullptr));
    D3DLOCKED_BOX linesBox;
    Check(density->LockBox(0,&linesBox,nullptr,0));
    for(int z=0;z<128;++z)
        for(int y=0;y<128;++y)
            memcpy((char*)linesBox.pBits+z*linesBox.SlicePitch+y*linesBox.RowPitch,&field[(z*128+y)*128],128*4);
    Check(density->UnlockBox(0));
    Check(d->SetTexture(3,density));
    for(auto state:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER})
        Check(d->SetSamplerState(3,state,D3DTEXF_LINEAR));
    for(auto state:{D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})
        Check(d->SetSamplerState(3,state,D3DTADDRESS_WRAP));
