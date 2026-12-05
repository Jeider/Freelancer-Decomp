 D3DADAPTER_IDENTIFIER9 adapter={};Check(api->GetAdapterIdentifier(0,0,&adapter));
 printf("GPU %s; output %ux%u, march %ux%u, %.0f steps\n",adapter.Description,W,H,LW,LH,c[10][0]);
 IDirect3DQuery9 *start=nullptr,*end=nullptr,*frequency=nullptr,*disjoint=nullptr;
 Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&start));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
 Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&frequency));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
 FILE* output=fopen(argv[4],"wb");Require(output!=nullptr,"timing CSV");
 fprintf(output,"camera,depth,march_width,march_height,median_ms,p95_ms\n");
 for(int camera=0;camera<2;++camera){
  if(camera){
   for(int index:{13,14,15})c[index][0]+=1200*c[index][3];
   c[105][0]+=1200*c[103][2];
  }
  for(float distance:{1500.f,6000.f,100000.f}){
   setDepth(distance,false);std::vector<double> times;
   for(int frame=0;frame<48;++frame){
    Check(d->BeginScene());Check(disjoint->Issue(D3DISSUE_BEGIN));Check(start->Issue(D3DISSUE_END));
    pass(true);pass(false);
    Check(end->Issue(D3DISSUE_END));Check(disjoint->Issue(D3DISSUE_END));Check(frequency->Issue(D3DISSUE_END));Check(d->EndScene());
    UINT64 a,b,hz;BOOL bad;Query(end,&b,8);Query(start,&a,8);Query(frequency,&hz,8);Query(disjoint,&bad,4);
    if(frame>=8&&!bad&&hz)times.push_back(double(b-a)*1000/hz);
   }
   Require(times.size()>=30,"stable GPU timestamps");std::sort(times.begin(),times.end());
   auto t=transmission();Require(std::isfinite(t.first),"finite output");
   printf("Camera %d depth %.0f: median %.3f ms p95 %.3f ms, T %.5f\n",camera,distance,
          times[times.size()/2],times[(times.size()-1)*95/100],t.first);
   fprintf(output,"%d,%.0f,%u,%u,%.6f,%.6f\n",camera,distance,LW,LH,
           times[times.size()/2],times[(times.size()-1)*95/100]);
   if(distance==100000.f){
    // Same clear background for a visual check; never include readback in timings.
    Check(d->SetRenderTarget(0,back));
    Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff03020b,1,0));
    Check(d->BeginScene());pass(false);Check(d->EndScene());
    char image[1024];sprintf(image,"%s_camera%d.png",argv[4],camera);
    Check(D3DXSaveSurfaceToFileA(image,D3DXIFF_PNG,back,nullptr,nullptr));
   }
  }
 }
 fclose(output);
 return 0;
