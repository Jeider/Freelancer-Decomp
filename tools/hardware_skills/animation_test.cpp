template<class Panel> void CheckPanel(char const* name)
{
    for(double fps:{30.,60.,144.})
    {
        frameTime=1/fps;
        Panel panel;
        float firstScale=0;
        for(int cycle=0;cycle<2;++cycle)
        {
            // Fresh meshes start at full size; a previously closed mesh is small.
            float const home[]={panel.center.X,-.370f,0};
            float const middle[]={panel.center.X,panel.center.Y,0};
            panel.motion=Panel::Motion::OpeningSlide;
            panel.ButtonMover::Start(AnimSeconds);
            panel.ButtonMover::AddButton(&panel.icon,home,middle);
            while(panel.ButtonMover::IsActive())panel.ButtonMover::Update();

            // This is the frame drawn immediately after the mover's callback.
            // There must be no full-sized flash before the first scaler update.
            float previous=panel.panel.frame.Rotation.D[0][0];
            if(cycle==0)firstScale=previous;
            printf("%s %g fps, opening %d: initial scale %.6f\n",name,fps,cycle+1,previous);
            fflush(stdout);
            assert(previous>=.1f && previous<.2f);
            assert(std::abs(previous-firstScale)<.00001f);
            assert(panel.motion==Panel::Motion::OpeningScale);
            while(panel.ButtonScaler::IsActive())
            {
                panel.ButtonScaler::Update();
                float scale=panel.panel.frame.Rotation.D[0][0];
                assert(scale>=previous && scale<=1);
                previous=scale;
            }
            assert(panel.motion==Panel::Motion::None && previous==1);
            assert(panel.panel.frame.Translation.X==panel.center.X);
            assert(panel.panel.frame.Translation.Y==panel.center.Y);

            panel.motion=Panel::Motion::ClosingScale;
            panel.ButtonScaler::Start(AnimSeconds);
            panel.ButtonScaler::AddButton(&panel.panel,1,.1f);
            while(panel.ButtonScaler::IsActive())
            {
                panel.ButtonScaler::Update();
                float scale=panel.panel.frame.Rotation.D[0][0];
                assert(scale<=previous && scale>=.09999f);
                previous=scale;
            }
            assert(panel.motion==Panel::Motion::ClosingSlide);
            assert(panel.icon.Offset[0]==panel.center.X && panel.icon.Offset[1]==panel.center.Y);
            while(panel.ButtonMover::IsActive())panel.ButtonMover::Update();
            assert(panel.motion==Panel::Motion::None);
            assert(panel.icon.Offset[0]==home[0] && panel.icon.Offset[1]==home[1]);
        }
    }
}
int main()
{
    CheckPanel<HUD_Health>("Health");
    CheckPanel<HUD_Targeting>("Targeting");
    puts("PASS: native HUD animation, first/repeated opening, monotonic scale and return to icon home");
}
