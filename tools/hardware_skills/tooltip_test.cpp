int main(){
    unsigned cases=0;
    for(int width:{1280,1920,3440})for(int height:{1024,1080,1440})
    for(int textWidth:{80,320,440})for(int textHeight:{18,36,54})for(float depth:{1.f,1.5f}){
        camera.Viewport[2]=width;camera.Viewport[3]=height;
        camera.ScreenCenterX=width*.5f;camera.ScreenCenterY=height*.5f;
        camera.XScale=height/0.8f;camera.YScale=-camera.XScale; // Native camera's Y scale is negative.
        float const shift=std::fmax(0.f,(width-height*4.f/3.f)*.5f)/camera.XScale;
        FToolTipHoverInfo info;info.bLive=kToolTipAnchorAbove;
        info.WorldPos[0]=(.453f+shift)*depth;info.WorldPos[1]=-.038f*depth;info.WorldPos[2]=-depth;
        NnToolTipControl tip;tip.Text.width=textWidth;tip.Text.height=textHeight;
        float first[3]={};
        for(int cursor=0;cursor<3;++cursor){
            cursorRay[0]=-.35f+cursor*.3f;cursorRay[1]=.3f-cursor*.25f;
            tip.RepositionAfterCaption(&info);
            if(!cursor)memcpy(first,tip.Position,sizeof(first));
            else assert(!memcmp(first,tip.Position,sizeof(first))); // No following the mouse.
            float const bottom=tip.Position[1]-(textHeight+2)/camera.XScale;
            assert(std::fabs(bottom-(-.038f+.008f))<.00001f); // Whole caption, including its border, above the frame.
            float const left=camera.ScreenCenterX+tip.Position[0]*camera.XScale;
            assert(left>=-.01f&&left+textWidth+4<=width+.01f);
            ++cases;
        }
        // Existing HUD tooltips retain their native lower-left box anchor.
        info.bLive=1;info.HalfExtents[0]=.04f*depth;info.HalfExtents[1]=.05f*depth;
        tip.RepositionAfterCaption(&info);
        assert(std::fabs(tip.Position[1]-(-.038f-.05f-.03f))<.00001f);
        // Free cursor tooltips still follow the cursor.
        info.bLive=0;cursorRay[0]=0;cursorRay[1]=0;tip.RepositionAfterCaption(&info);float x=tip.Position[0];
        cursorRay[0]=.1f;tip.RepositionAfterCaption(&info);assert(tip.Position[0]>x);
    }
    printf("PASS: %u native tooltip placements; above frame, fixed under cursor movement, caption height and viewport clamping; retail anchors preserved\n",cases);
}
