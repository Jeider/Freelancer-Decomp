#pragma once
#include "cargo_route_config.h"
#include "common_id.h"
#include <map>

namespace CargoRoute {
struct TradePoint {
    std::string root, traders;
};

// The native reader owns its input buffer. Keep only the decoded offers.
struct Catalog {
    std::map<std::string,TradePoint> points;
    std::map<unsigned,std::vector<Config>> boards;
    std::map<unsigned,unsigned> terminals;
    std::map<unsigned,std::pair<unsigned,size_t>> index;

    Config const* first(unsigned base) const {
        auto board=boards.find(base);
        if(board==boards.end())return nullptr;
        for(auto const& offer:board->second)
            if(offer.route.stages.front().terminal==offer.ports.front().nickname)return &offer;
        // A receiving depot may commission a pickup at another station.
        return board->second.empty()?nullptr:&board->second.front();
    }
    Config const* find(std::string const& nickname,unsigned revision) const {
        auto position=index.find(CreateID(nickname.c_str()));
        if(position==index.end())return nullptr;
        auto const& offer=boards.at(position->second.first)[position->second.second];
        return offer.route.nickname==nickname && offer.route.revision==revision?&offer:nullptr;
    }
    Port const* terminal(unsigned id) const {
        auto it=terminals.find(id);
        if(it==terminals.end())return nullptr;
        return &boards.at(it->second).front().ports.front();
    }
    bool read(INI_Reader& in) {
        if(!in.read_header() || !in.is_header("Catalog"))return false;
        int count=-1;
        Catalog next;
        while(in.read_value()) {
            if(in.is_value("count"))count=in.get_value_int(0);
            else if(in.is_value("point")) {
                if(in.get_num_parameters()!=3)return false;
                std::string name=in.get_value_string(0);
                TradePoint point{in.get_value_string(1),in.get_value_string(2)};
                if(name.empty() || point.root.empty() || point.traders.empty() ||
                   !next.points.emplace(name,point).second)return false;
            }
        }
        if(count<0)return false;
        for(int i=0;i<count;++i) {
            Config offer;
            if(!offer.read(in,true) || offer.ports.empty())return false;
            auto origin=next.points.find(offer.ports.front().object);
            if(origin==next.points.end() || origin->second.root!=offer.base ||
               origin->second.traders!=offer.route.employer)return false;
            for(auto const& port:offer.ports)
                if(!next.points.count(port.object) || port.nickname!=port.object ||
                   (port.terminalSlots.empty() && port.sourceHardpoints.empty()))return false;
            unsigned base=CreateID(offer.base.c_str());
            unsigned id=CreateID(offer.route.nickname.c_str());
            auto& board=next.boards[base];
            if(!base || !id || (!board.empty() && (board.front().base!=offer.base ||
               board.front().ports.front().object!=offer.ports.front().object)))return false;
            if(!next.index.emplace(id,std::make_pair(base,board.size())).second)return false;
            board.push_back(std::move(offer));
        }
        if(in.read_header())return false;
        for(auto const& board:next.boards) {
            auto* offer=next.first(board.first);
            if(!offer)return false;
            unsigned id=CreateID(offer->ports.front().object.c_str());
            if(!id || !next.terminals.emplace(id,board.first).second)return false;
        }
        *this=std::move(next);
        return true;
    }
};
}
