export type LngLat = [number, number];

export type Category = {
  name: string;
  count: number;
  emoji: string;
  icon?: string;
};

export type DistrictProps = {
  district: {
    id: string;
    name: string;
    nameRaw?: string | null;
    okrug?: string | null;
    kind?: string;
    polygon: LngLat[];
    bbox?: number[];
    center?: number[];
    areaKm2?: number;
    pointsCount?: number;
  };
  categories: Category[];
  review: string;
  reviewAuthor?: string;
  aiHook: string;
  cta?: {
    title?: string;
    subtitle?: string;
    button?: string;
  };
  meta?: {
    dataHash?: string;
    version?: number;
    [key: string]: unknown;
  };
};

export type Viewport = {
  width: number;
  height: number;
};
