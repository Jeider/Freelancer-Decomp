// The contract supplies a berth. The issuing service owns the independent catalog.
namespace TradeShipyard {
struct Config {
    float terminalRange=0;
    CargoRoute::ShipList catalog;

    bool read(INI_Reader& in) {
        while(in.read_header()) {
            if(in.is_header("Terminal")) while(in.read_value()) {
                if(in.is_value("range"))terminalRange=float(in.get_value_float(0));
            }
            else if(in.is_header("Preview")) while(in.read_value()) {
                if(in.is_value("rotate")) {
                    if(in.get_num_parameters()!=3)return false;
                    for(unsigned i=0;i<3;++i)catalog.preview.ypr[i]=float(in.get_value_float(i));
                }
                else if(in.is_value("fov"))catalog.preview.fov=float(in.get_value_float(0));
                else if(in.is_value("margin"))catalog.preview.margin=float(in.get_value_float(0));
            }
            else if(in.is_header("Fleet")) while(in.read_value()) {
                bool train=in.is_value("train");
                if(!train && !in.is_value("transport"))continue;
                if(in.get_num_parameters()!=(train?6:2) || catalog.count==std::size(catalog.ships))return false;
                CargoRoute::ShipChoice choice;
                choice.ship=CreateID(in.get_value_string(0));
                choice.title=in.get_value_int(1);
                if(!choice.ship || !choice.title)return false;
                if(train) {
                    choice.trailer=CreateID(in.get_value_string(2));
                    choice.trailerLoadout=CreateID(in.get_value_string(3));
                    choice.wagons=in.get_value_int(4);
                    choice.capacity=in.get_value_int(5);
                    if(!choice.trailer || !choice.trailerLoadout || !choice.wagons || choice.wagons>choice.capacity ||
                       !choice.capacity || choice.capacity>CargoRoute::MaxCargoSlots)return false;
                }
                for(unsigned i=0;i<catalog.count;++i)
                    if(catalog.ships[i].id()==choice.id())return false;
                catalog.ships[catalog.count++]=choice;
            }
        }
        for(float angle:catalog.preview.ypr)if(!std::isfinite(angle))return false;
        return terminalRange>0 && std::isfinite(terminalRange) && catalog.count &&
               catalog.preview.fov>0 && catalog.preview.fov<180 &&
               catalog.preview.margin>=0 && catalog.preview.margin<.5f;
    }
};

Config const& config() {
    static Config const result=[] {
        Config data;
        INI_Reader in;
        std::string path=std::string(NomadExeDirectory())+"..\\DATA_EXTRA\\TRADE\\shipyard.ini";
        if(in.open(path.c_str(),false) && data.read(in))return data;
        FDUMP(0x100001,"CargoRoute: invalid shipyard configuration %s",path.c_str());
        data.catalog={};
        return data;
    }();
    return result;
}
}
