import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import type { Asset } from "@/lib/types";
import { fadeUp } from "@/lib/motion";
import { imageSrc } from "@/lib/utils";
import { StatusBadge } from "./StatusBadge";

export function AssetCard({ asset }: { asset: Asset }) {
  return (
    <motion.div variants={fadeUp} layout>
      <Link
        to={`/assets/${asset.id}`}
        data-testid={`asset-card-${asset.id}`}
        className="panel hover-lift group block overflow-hidden focus-visible:outline-fg"
      >
        <div className="relative h-44 overflow-hidden border-b border-line bg-surface">
          <img
            src={imageSrc(asset.image_key)}
            alt={asset.name}
            loading="lazy"
            className="mono-img h-full w-full object-cover transition-transform duration-700 group-hover:scale-[1.04]"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-bg/80 via-transparent to-transparent" />
          <div className="absolute left-3 top-3"><StatusBadge status={asset.status} /></div>
          <span className="num absolute bottom-3 left-3 text-xs text-fg2">{asset.tag}</span>
          <ArrowUpRight className="absolute right-3 top-3 h-4 w-4 text-fg2 opacity-0 transition-opacity group-hover:opacity-100" />
        </div>
        <div className="space-y-3 p-4">
          <div>
            <h3 className="text-[15px] font-medium leading-snug text-fg">{asset.name}</h3>
            <p className="mt-1 text-[13px] text-muted">{asset.asset_type} · {asset.area}</p>
          </div>
          <div className="flex items-center justify-between border-t border-line-soft pt-3 text-xs text-fg2">
            <span className="num">{asset.sensors.length} channels</span>
            <span className="num">Crit. {asset.criticality}</span>
            <span className="num">{asset.open_case_ids.length} open case{asset.open_case_ids.length === 1 ? "" : "s"}</span>
          </div>
        </div>
      </Link>
    </motion.div>
  );
}
