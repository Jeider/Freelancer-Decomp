// Replay the production camera and shell constants over a synthetic depth texture.
void Check(HRESULT Result)
{
    if (FAILED(Result))
    {
        printf("D3D9 failure %08lx\n", Result);
        exit(2);
    }
}

std::vector<DWORD> Bytecode(const char* File)
{
    FILE* F = nullptr;
    assert(!fopen_s(&F, File, "rb"));
    fseek(F, 0, SEEK_END);
    std::vector<DWORD> Words(ftell(F) / 4);
    rewind(F);
    assert(fread(Words.data(), 4, Words.size(), F) == Words.size());
    fclose(F);
    return Words;
}

void TestGPU(const float* Params)
{
    HWND Window = CreateWindowA("STATIC","Exclusion test",WS_POPUP,0,0,W,H,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* API = Direct3DCreate9(D3D_SDK_VERSION);
    assert(Window && API);
    D3DPRESENT_PARAMETERS PP = {};
    PP.Windowed = TRUE;
    PP.SwapEffect = D3DSWAPEFFECT_DISCARD;
    PP.BackBufferFormat = D3DFMT_A8R8G8B8;
    PP.BackBufferWidth = W;
    PP.BackBufferHeight = H;
    IDirect3DDevice9* D = nullptr;
    Check(API->CreateDevice(0,D3DDEVTYPE_HAL,Window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&PP,&D));
    IDirect3DVertexShader9* VS = nullptr;
    IDirect3DPixelShader9* PS = nullptr;
    Check(D->CreateVertexShader(Bytecode("vs.bin").data(), &VS));
    Check(D->CreatePixelShader(Bytecode("ps.bin").data(), &PS));
    Check(D->SetVertexShader(VS));
    Check(D->SetPixelShader(PS));
    Check(D->SetPixelShaderConstantF(0,Params,12));
    IDirect3DTexture9* Scene = nullptr;
    Check(D->CreateTexture(W,H,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&Scene,nullptr));
    D3DLOCKED_RECT Lock;
    Check(Scene->LockRect(0,&Lock,nullptr,0));
    for (int Y=0; Y<H; ++Y)
    {
        auto* Row = (float*)((char*)Lock.pBits + Y*Lock.Pitch);
        for (int X=0; X<W; ++X)
        {
            // Alternating nearer hull, geometry just beyond the shell and sky.
            float DX = (2*(X+.5f)/W-1)*Params[8], DY = (1-2*(Y+.5f)/H)*Params[9];
            float Z = (X%3==0 ? 190.f : 210.f) / sqrtf(1+DX*DX+DY*DY);
            Row[X] = X%3==2 ? 1.f : Params[0]+Params[1]/Z;
        }
    }
    Check(Scene->UnlockRect(0));
    Check(D->SetTexture(0,Scene));
    Check(D->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
    Check(D->SetRenderState(D3DRS_ZENABLE,0));
    Check(D->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    Check(D->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));
    Check(D->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
    Check(D->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));
    float Quad[4][5]={{-1,1,0,0,0},{1,1,0,1,0},{-1,-1,0,0,1},{1,-1,0,1,1}};
    for (auto& V : Quad) { V[0]-=1.f/W; V[1]+=1.f/H; }
    Check(D->Clear(0,nullptr,D3DCLEAR_TARGET,0xff000000,1,0));
    Check(D->BeginScene());
    Check(D->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Quad,sizeof(Quad[0])));
    Check(D->EndScene());
    IDirect3DSurface9 *Target=nullptr, *Read=nullptr;
    Check(D->GetRenderTarget(0,&Target));
    Check(D->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Read,nullptr));
    Check(D->GetRenderTargetData(Target,Read));
    Check(Read->LockRect(&Lock,nullptr,D3DLOCK_READONLY));
    int Peak = 0;
    for (int Y=0; Y<H; ++Y)
    {
        auto* Row = (DWORD*)((char*)Lock.pBits + Y*Lock.Pitch);
        for (int X=0; X<W; ++X)
        {
            int R = (Row[X]>>16)&255, G = (Row[X]>>8)&255;
            assert((Row[X]&255)==0 && abs(2*G-R)<=2);
            assert(X%3==0 ? R==0 : R>=11 && R<=103);
            if (R>Peak) Peak=R;
        }
    }
    assert(Peak>=99);
    Check(Read->UnlockRect());
    Read->Release(); Target->Release(); Scene->Release();
    PS->Release(); VS->Release(); D->Release(); API->Release(); DestroyWindow(Window);
    puts("PASS D3D9 512 pixels: opaque foreground, sky, off-axis depth, scale, colour and alpha");
}
