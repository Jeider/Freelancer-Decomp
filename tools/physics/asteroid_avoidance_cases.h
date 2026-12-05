#pragma once
#include "asteroid_avoidance_math.h"
#include <cassert>
#include <cstdio>

inline void CheckAsteroidAvoidance() {
    using namespace AsteroidAvoidance;
    assert(std::fabs(Contact({100,0,0},{-100,0,0},20,3)-.8)<1e-9);
    assert(!std::isfinite(Contact({100,0,0},{100,0,0},20,3)));
    Vec origin{0,0,0},velocity{0,0,-80},goal{0,0,-3000},right{1,0,0},up{0,1,0};
    Handling ship{80,2,60};Memory memory;Result result{};
    auto choose=[&](Rock* rocks,unsigned count,Vec v) {
        return Choose(origin,v,goal,right,up,10,ship,rocks,count,result,&memory);
    };
    Rock rock{{0,0,-180},{0,0,0},30,77};
    assert(choose(&rock,1,velocity));
    assert(result.direction.z<-.96 && result.direction.z>-1 && result.strafe!=None && result.speedScale==1);
    Strafe side=result.strafe;
    rock.position.x=.1;assert(choose(&rock,1,velocity));assert(result.strafe==side);
    rock.position={0,0,100};assert(!choose(&rock,1,velocity));assert(!memory.engaged);
    rock.position={90,0,-90};assert(!choose(&rock,1,velocity)); // near but beside the route
    rock.position={0,0,-1800};assert(!choose(&rock,1,velocity));
    rock.position={0,0,-200};
    assert(!Choose(origin,velocity,{0,0,-40},right,up,10,ship,&rock,1,result));
    rock.position={0,0,-250};
    assert(choose(&rock,1,{0,0,-300}));assert(result.direction.z<=-std::cos(MaxTurn)+1e-9);
    assert(result.speedScale<1); // Actual cruise momentum is included.
    rock.position={50,0,-100};rock.velocity={-40,0,0};
    assert(choose(&rock,1,velocity)); // Moving rock crosses the route.

    rock={{0,0,-65},{0,0,0},30,77};ship.strafeAcceleration=0;
    assert(choose(&rock,1,velocity));assert(result.speedScale==0 && result.strafe==None);
    // A stopped ship still attempts a lateral escape, instead of selecting
    // the safe stationary path forever. Forward throttle remains zero.
    Rock wall{{0,0,-200},{0,0,0},180,88};ship.strafeAcceleration=60;memory={};
    for(unsigned tick=0;tick<30;++tick) {
        assert(choose(&wall,1,origin));
        assert(result.speedScale==0 && result.strafe!=None && result.direction.z==-1);
    }
    assert(!choose(nullptr,0,origin));assert(!memory.engaged);
    Rock overlap{{0,0,0},{0,0,0},100,99};
    assert(choose(&overlap,1,origin));assert(result.speedScale==0 && result.direction.z==-1);

    // Cruise is not a synonym for emergency braking. Distant unavoidable
    // rocks allow a strafe attempt; only actual near impact drops cruise.
    ship={300,2,60,true};memory={};rock={{0,0,-400},{0,0,0},30,77};
    assert(choose(&rock,1,{0,0,-300}));
    assert(result.speedScale==1 && !result.brakeCruise && result.strafe!=None);
    rock.position.z=-100;
    assert(choose(&rock,1,{0,0,-300}));
    assert(result.speedScale==0 && result.brakeCruise);
    rock.position.z=100;
    assert(!choose(&rock,1,{0,0,-300}));
    assert(!memory.braking);
    ship={300,2,100,true};rock={{0,0,-530},{0,0,0},30,77};memory={};
    assert(choose(&rock,1,{0,0,-300}));
    assert(result.speedScale==1 && !result.brakeCruise);

    Bounds hull;hull.valid=true;hull.half[0]=10;hull.half[1]=10;hull.half[2]=15;
    Rock tall{{45,0,-100},{0,0,0},201,123};
    tall.bounds.valid=true;tall.bounds.half[0]=8;tall.bounds.half[1]=200;tall.bounds.half[2]=8;
    // The old sphere intersects, but the ship passes beside the physical box.
    assert(std::isfinite(Contact(tall.position,{0,0,300},211,2)));
    assert(!std::isfinite(ContactBounds(tall.position,{0,0,300},10,2,hull,tall)));
    tall.position.x=0;
    assert(std::isfinite(ContactBounds(tall.position,{0,0,300},10,2,hull,tall)));
    // Rotate the tall axis across the route: it must become an obstruction.
    tall.position.x=45;tall.bounds.axes[0]={0,-1,0};tall.bounds.axes[1]={1,0,0};
    assert(std::isfinite(ContactBounds(tall.position,{0,0,300},10,2,hull,tall)));

    // Installed upright Badlands SUR: 63.456 x 274.541 x 62.780 metres.
    // With a 16.7 m/s lateral top speed, the old two-second forecast starts
    // too late and brakes. Begin while forward speed can still be retained.
    Rock badlands{{0,0,-300},{0,0,0},145.54,321};
    badlands.bounds.valid=true;
    badlands.bounds.half[0]=31.728;badlands.bounds.half[1]=137.271;badlands.bounds.half[2]=31.39;
    Handling slowStrafe{80,6,100};
    memory={};
    assert(Choose(origin,velocity,goal,right,up,15,slowStrafe,&badlands,1,result,&memory,hull));
    assert(result.strafe==Left || result.strafe==Right);
    assert(result.speedScale==1 && !result.brakeCruise);
    badlands.position.x=70;memory={};
    assert(!Choose(origin,velocity,goal,right,up,15,slowStrafe,&badlands,1,result,&memory,hull));

    // The first rock has been passed. Continuing its held left strafe would
    // hit the next rock, but releasing strafe keeps a clear full-speed route.
    // Do not brake just to preserve the previous maneuver's direction.
    Rock nextRock=badlands;nextRock.position={-55,0,-140};
    memory={321,Left,true,false};
    Vec sideways{-100.0/6,0,-80};
    assert(Clearance(origin,sideways,velocity,6,2,17,&nextRock,1,hull)>=0);
    assert(Choose(origin,sideways,goal,right,up,15,slowStrafe,&nextRock,1,result,&memory,hull));
    assert(result.speedScale==1 && !result.brakeCruise && result.strafe==None);

    for (double yaw : {0.0,.6,1.3}) for (double forwardSpeed : {80.0,300.0}) {
        badlands.position={0,0,-1000};
        badlands.bounds.axes[0]={std::cos(yaw),0,-std::sin(yaw)};
        badlands.bounds.axes[2]={std::sin(yaw),0,std::cos(yaw)};
        Vec position{},v{0,0,-forwardSpeed};Memory state;
        Handling handling{forwardSpeed,6,100,forwardSpeed>80};
        unsigned stops=0,strafes=0;double firstDistance=0;
        for(unsigned tick=0;tick<800 && position.z>-1250;++tick) {
            Vec forward=Unit(Sub(goal,position),{0,0,-1});
            Vec r=Unit(Cross(forward,up),right);
            Bounds box=hull;box.axes[0]=r;box.axes[2]=Mul(forward,-1);
            Result command{forward,1,None};
            Choose(position,v,goal,r,up,15,handling,&badlands,1,command,&state,box);
            bool braking=command.speedScale<1 || command.brakeCruise;
            if(braking && stops==0 && handling.cruise)
                assert(ContactBounds(Sub(badlands.position,position),Mul(v,-1),17,6,box,badlands)<=.35);
            stops+=braking;
            if(command.strafe!=None && strafes++==0) firstDistance=std::sqrt(Dot(Sub(position,badlands.position),Sub(position,badlands.position)));
            Vec sides[]={{0,0,0},Mul(r,-1),r,up,Mul(up,-1)};
            assert(Dot(command.direction,forward)>=std::cos(MaxTurn)-1e-9);
            Vec target=Add(Mul(command.direction,handling.speed*command.speedScale),Mul(sides[command.strafe],handling.strafeAcceleration/handling.dragRate));
            double dt=.05,decay=std::exp(-handling.dragRate*dt);
            Vec next=Add(position,Add(Mul(target,dt),Mul(Sub(v,target),(1-decay)/handling.dragRate)));
            assert(!std::isfinite(ContactBounds(Sub(position,badlands.position),Sub(next,position),15,1,box,badlands)));
            position=next;v=Add(target,Mul(Sub(v,target),decay));
        }
        printf("Badlands speed %.0f yaw %.1f: first strafe %.1fm, stops %u, passed %d\n",forwardSpeed,yaw,firstDistance,stops,position.z<-1250);
        fflush(stdout);
        assert(strafes>0 && firstDistance>200 && (handling.cruise || stops==0) && position.z<-1250);
    }

    // Closed-loop motion with drag, finite acceleration and route-facing axes.
    // This verifies actual clearance and eventual progress, not just output flags.
    auto flight=[&](Handling handling,Vec initial,Rock obstacle,double radius,unsigned ticks) {
        Vec position{0,0,0},v=initial;Memory state;Strafe previous=None;
        unsigned flips=0,stops=0,active=0;double minimum=1e9;
        for(unsigned tick=0;tick<ticks;++tick) {
            Vec forward=Unit(Sub(goal,position),{0,0,-1});
            Vec r=Unit(Cross(forward,up),right);
            Result command{forward,1,None};
            if(Choose(position,v,goal,r,up,radius,handling,&obstacle,1,command,&state)) ++active;
            assert(Dot(command.direction,forward)>=std::cos(MaxTurn)-1e-9);
            if(command.strafe!=None) {
                flips+=previous!=None && previous!=command.strafe;
                previous=command.strafe;
            }
            stops+=command.speedScale==0;
            Vec sides[]={{0,0,0},Mul(r,-1),r,up,Mul(up,-1)};
            Vec target=Add(Mul(command.direction,handling.speed*command.speedScale),
                Mul(sides[command.strafe],handling.strafeAcceleration/handling.dragRate));
            const double dt=.05,decay=std::exp(-handling.dragRate*dt);
            position=Add(position,Add(Mul(target,dt),Mul(Sub(v,target),(1-decay)/handling.dragRate)));
            v=Add(target,Mul(Sub(v,target),decay));
            obstacle.position=Add(obstacle.position,Mul(obstacle.velocity,dt));
            Vec delta=Sub(position,obstacle.position);
            minimum=(std::min)(minimum,std::sqrt(Dot(delta,delta))-radius-obstacle.radius);
        }
        printf("flight: z %.1f, gap %.2f, active %u, stops %u, side changes %u\n",
            position.z,minimum,active,stops,flips);
        assert(minimum>=0 && flips<3 && active>0);
        return position;
    };
    Vec end=flight({80,2,60},{0,0,-80},{{0,0,-180},{0,0,0},30,77},10,400);
    assert(end.z<-900);
    end=flight({80,2,60},{0,0,-300},{{0,0,-250},{0,0,0},50,77},10,400);
    assert(end.z<-900);
    end=flight({300,2,100,true},{0,0,-300},{{0,0,-530},{0,0,0},30,77},10,120);
    assert(end.z<-1500);
    flight({80,.25,1},{0,0,-80},{{0,0,-500},{0,0,0},80,77},50,400);
    puts("PASS strafe/braking: turn limited to 15 degrees, cruise approach, blocked stop, side persistence, moving/irrelevant rocks and finite ship response");
}
